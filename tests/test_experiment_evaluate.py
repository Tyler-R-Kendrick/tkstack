"""Contracts for deterministic, attributable experiment evaluation."""

import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "skills/hill-climb/scripts/experiment_evaluate.py"
SPEC = importlib.util.spec_from_file_location("experiment_evaluate", PATH)
evaluation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evaluation)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name, value in (("base.txt", "lost fields"), ("fixed.txt", "values retained"),
                            ("base-submission", "baseline payload"), ("fixed-submission", "candidate payload"),
                            ("case-input", "invalid last field fixture")):
            (self.root / name).write_text(value)
        self.spec = {
            "version": 1, "contract": "a" * 64, "evaluator": "b" * 64,
            "baseline": {"commit": "1" * 40, "tree": "2" * 40},
            "candidate": {"commit": "3" * 40, "tree": "4" * 40},
            "assignments": [{"case": "invalid-last-field", "rep": 0}],
            "required_gates": ["valid-submit"], "metric": "recovery",
            "direction": "higher", "min_gain": 1, "noise_floor": 0,
            "deterministic": True, "required_qualitative": ["recovery"],
        }
        self.baseline = [self.row("baseline", "base.txt", 1)]
        self.candidate = [self.row("candidate", "fixed.txt", 3)]

    def row(self, which, name, score):
        submission = "base-submission" if which == "baseline" else "fixed-submission"
        return {
            **self.spec[which], "contract": self.spec["contract"],
            "evaluator": self.spec["evaluator"], "case": "invalid-last-field", "rep": 0,
            "status": "completed", "gates": {"valid-submit": True},
            "metrics": {"recovery": score}, "work_count": 1,
            "qualitative": {"recovery": {"rating": score, "evidence": [name], "rationale": "Observed interaction"}},
            "artifacts": [{"path": name, "sha256": hashlib.sha256((self.root / name).read_bytes()).hexdigest()}],
            "case_sha256": hashlib.sha256((self.root / "case-input").read_bytes()).hexdigest(),
            "case_artifact": {"path": "case-input", "sha256": hashlib.sha256((self.root / "case-input").read_bytes()).hexdigest()},
            "submission_artifacts": [{"path": submission, "sha256": hashlib.sha256((self.root / submission).read_bytes()).hexdigest()}],
        }

    def compare(self):
        return evaluation.compare(self.spec, self.baseline, self.candidate, self.root)

    def test_feedback_and_qualifying_recovery(self):
        change = evaluation.feedback_revision("F-1", "I have to re-enter valid fields.",
            "Correction should preserve valid values.", "A shorter flow that discards input is poor.",
            "a" * 64, "c" * 64, ["recovery-rubric"])
        self.assertEqual(change["observation"], "I have to re-enter valid fields.")
        calibration = [{"id": "good", "expected": True, "observed": True},
                       {"id": "loss", "expected": False, "observed": False},
                       {"id": "shorter-loss", "expected": False, "observed": False}]
        check = evaluation.validate_calibration(calibration)
        self.assertEqual((check["qualified"], check["scope"]), (True, {"kind": "boolean_examples"}))
        self.assertEqual(self.compare()["decision"], "eligible")
        self.assertEqual(self.compare()["target"]["gain"], 2)
        calibration[2]["observed"] = True
        self.assertFalse(evaluation.validate_calibration(calibration)["boolean_labels_match"])

    def test_provenance_must_prove_direct_or_same_tree_identity(self):
        source = {"commit": "5" * 40, "tree": self.spec["candidate"]["tree"]}
        self.candidate[0]["provenance"] = {"kind": "same-tree", "run_key": "run-1", "source": source}
        self.assertEqual(self.compare()["decision"], "eligible")
        for invalid in (
            {"kind": "direct", "run_key": "run-1", "source": source},
            {"kind": "same-tree", "run_key": "run-1",
             "source": {"commit": "5" * 40, "tree": "6" * 40}},
            {"kind": "same-tree", "run_key": "", "source": source},
        ):
            self.candidate[0]["provenance"] = invalid
            self.assertEqual(self.compare()["decision"], "inconclusive")

    def test_candidate_required_failure_rejects(self):
        self.candidate[0]["gates"]["valid-submit"] = False
        self.assertEqual(self.compare()["decision"], "reject")

    def test_new_candidate_gate_can_fail_baseline_but_must_pass_candidate(self):
        self.spec["candidate_only_gates"] = ["preserves-input"]
        self.baseline[0]["gates"]["preserves-input"] = False
        self.candidate[0]["gates"]["preserves-input"] = True
        self.assertEqual(self.compare()["decision"], "eligible")
        self.candidate[0]["gates"]["preserves-input"] = False
        self.assertEqual(self.compare()["decision"], "reject")
        self.candidate[0]["gates"]["preserves-input"] = True
        del self.baseline[0]["gates"]["preserves-input"]
        self.assertEqual(self.compare()["decision"], "inconclusive")

    def test_preservation_gate_still_requires_baseline(self):
        self.baseline[0]["gates"]["valid-submit"] = False
        self.assertEqual(self.compare()["decision"], "inconclusive")

    def test_gate_classes_must_be_disjoint(self):
        self.spec["candidate_only_gates"] = ["valid-submit"]
        with self.assertRaisesRegex(ValueError, "disjoint"):
            self.compare()

    def test_incomplete_unknown_or_wrong_identity_never_eligible(self):
        for mutation in (lambda x: x.clear(),
                         lambda x: x[0].update(status="error"),
                         lambda x: x[0].update(tree="9" * 40),
                         lambda x: x[0].update(contract="9" * 64),
                         lambda x: x[0].update(evaluator="9" * 64),
                         lambda x: x[0]["gates"].update({"valid-submit": None}),
                         lambda x: x[0].update(qualitative={}),
                         lambda x: x[0]["qualitative"]["recovery"].update(rating=None)):
            rows = copy.deepcopy(self.candidate)
            mutation(rows)
            self.assertEqual(evaluation.compare(self.spec, self.baseline, rows, self.root)["decision"], "inconclusive")

    def test_changed_or_missing_evidence_is_inconclusive(self):
        (self.root / "fixed.txt").write_text("changed")
        self.assertEqual(self.compare()["decision"], "inconclusive")

    def test_wrong_assignments_duplicates_and_nonfinite_are_inconclusive(self):
        for rows in ([self.candidate[0], self.candidate[0]],
                     [dict(self.candidate[0], rep=9)],
                     [dict(self.candidate[0], metrics={"recovery": float("nan")})]):
            self.assertEqual(evaluation.compare(self.spec, self.baseline, rows, self.root)["decision"], "inconclusive")

    def test_score_below_meaningful_change_rejects(self):
        self.candidate[0]["metrics"]["recovery"] = 1.5
        self.candidate[0]["qualitative"]["recovery"]["rating"] = 1.5
        self.assertEqual(self.compare()["decision"], "reject")

    def test_different_amount_of_work_is_not_a_valid_comparison(self):
        self.candidate[0]["work_count"] = 2
        self.assertEqual(self.compare()["decision"], "inconclusive")

    def test_guardrail_regression_rejects_quality_gain(self):
        self.spec["guardrails"] = [{"metric": "latency", "direction": "lower", "tolerance": 2}]
        self.baseline[0]["metrics"]["latency"] = 100
        self.candidate[0]["metrics"]["latency"] = 103
        self.assertEqual(self.compare()["decision"], "reject")
        self.candidate[0]["metrics"]["latency"] = 101
        self.assertEqual(self.compare()["decision"], "eligible")

    def test_guardrail_regression_cannot_hide_behind_better_other_case(self):
        self.spec["guardrails"] = [{"metric": "latency", "direction": "lower", "tolerance": 1}]
        self.spec["assignments"].append({"case": "other", "rep": 0})
        for rows in (self.baseline, self.candidate):
            other = copy.deepcopy(rows[0])
            other["case"] = "other"
            rows.append(other)
        self.baseline[0]["metrics"]["latency"] = 100
        self.baseline[1]["metrics"]["latency"] = 100
        self.candidate[0]["metrics"]["latency"] = 102
        self.candidate[1]["metrics"]["latency"] = 98
        result = self.compare()
        self.assertNotEqual(result["decision"], "eligible")
        self.assertIn("invalid-last-field", " ".join(result["reasons"]))

    def test_new_measurement_regrades_same_artifacts_in_four_cells(self):
        new_spec = copy.deepcopy(self.spec)
        new_spec["contract"], new_spec["evaluator"] = "c" * 64, "d" * 64
        new_base, new_fixed = copy.deepcopy(self.baseline), copy.deepcopy(self.candidate)
        for row in new_base + new_fixed:
            row.update(contract=new_spec["contract"], evaluator=new_spec["evaluator"])
        (self.root / "new-grade").write_text("new evaluator gives rating 4")
        new_fixed[0]["artifacts"] = [{"path": "new-grade", "sha256": hashlib.sha256((self.root / "new-grade").read_bytes()).hexdigest()}]
        new_fixed[0]["metrics"]["recovery"] = 4
        new_fixed[0]["qualitative"]["recovery"].update(rating=4, evidence=["new-grade"])
        matrix = evaluation.regrade_matrix(self.spec, new_spec, self.baseline, self.candidate,
                                            new_base, new_fixed, self.root)
        self.assertEqual(matrix["decision"], "complete")
        self.assertEqual(matrix["old"]["target"]["gain"], 2)
        self.assertEqual(matrix["new"]["target"]["gain"], 3)
        (self.root / "other.txt").write_text("substitution")
        new_fixed[0]["submission_artifacts"] = [{"path": "other.txt", "sha256": hashlib.sha256(b"substitution").hexdigest()}]
        self.assertEqual(evaluation.regrade_matrix(self.spec, new_spec, self.baseline,
            self.candidate, new_base, new_fixed, self.root)["decision"], "inconclusive")

    def test_regrade_rejects_changed_or_missing_case_input_digest(self):
        new_spec = copy.deepcopy(self.spec)
        new_spec.update(contract="c" * 64, evaluator="d" * 64)
        before, after = copy.deepcopy(self.baseline), copy.deepcopy(self.candidate)
        for row in before + after:
            row.update(contract=new_spec["contract"], evaluator=new_spec["evaluator"])
        after[0]["case_sha256"] = "e" * 64
        self.assertEqual(evaluation.regrade_matrix(self.spec, new_spec, self.baseline,
            self.candidate, before, after, self.root)["decision"], "inconclusive")
        del after[0]["case_sha256"]
        self.assertEqual(evaluation.regrade_matrix(self.spec, new_spec, self.baseline,
            self.candidate, before, after, self.root)["decision"], "inconclusive")

    def test_regrade_rejects_missing_or_tampered_case_and_submission_bytes(self):
        new_spec = copy.deepcopy(self.spec)
        new_spec.update(contract="c" * 64, evaluator="d" * 64)
        before, after = copy.deepcopy(self.baseline), copy.deepcopy(self.candidate)
        for row in before + after:
            row.update(contract=new_spec["contract"], evaluator=new_spec["evaluator"])
        del after[0]["case_artifact"]
        self.assertEqual(evaluation.regrade_matrix(self.spec, new_spec, self.baseline,
            self.candidate, before, after, self.root)["decision"], "inconclusive")
        after[0]["case_artifact"] = copy.deepcopy(self.candidate[0]["case_artifact"])
        (self.root / "case-input").write_text("mutated fixture")
        self.assertEqual(evaluation.regrade_matrix(self.spec, new_spec, self.baseline,
            self.candidate, before, after, self.root)["decision"], "inconclusive")

    def noisy(self, cases, reps, gain, spread, guard=lambda case: 0):
        """Alternate each side by +-spread around its mean, out of phase between sides."""
        self.spec.update(deterministic=False, noise_floor=0.1, required_qualitative=[])
        self.spec["assignments"] = [{"case": f"c{case}", "rep": rep} for case in range(cases) for rep in range(reps)]
        self.baseline, self.candidate = [], []
        for item in self.spec["assignments"]:
            swing = spread * (-1) ** item["rep"]
            for rows, side, name, mean, latency in (
                    (self.baseline, "baseline", "base.txt", 1 + swing, 100 + swing),
                    (self.candidate, "candidate", "fixed.txt", 1 + gain - swing, 100 - swing + guard(item["case"]))):
                rows.append({**self.row(side, name, mean), **item, "qualitative": {}})
                rows[-1]["metrics"]["latency"] = latency
        return self.compare()

    def test_stochastic_evidence_accumulates_and_repeat_noise_blocks_small_samples(self):
        self.assertEqual(self.noisy(2, 1, 9, 0)["decision"], "inconclusive")
        few = self.noisy(2, 2, 5, 4)
        self.assertEqual(few["decision"], "inconclusive")
        self.assertGreater(few["gain_noise_half_width"], 5)
        many = self.noisy(20, 10, 5, 4)
        self.assertEqual(many["decision"], "eligible")
        # A true gain smaller than one draw's SD must still be provable.
        self.assertEqual(self.noisy(20, 10, 3, 4)["decision"], "eligible")
        self.assertGreater(self.noisy(20, 10, 3, 4)["observed_baseline_noise"], 3)
        self.assertEqual(self.noisy(20, 10, 1.1, 4)["decision"], "inconclusive")

    def test_stochastic_guardrail_blocks_real_case_loss_and_reports_unclear_one(self):
        self.spec["guardrails"] = [{"metric": "latency", "direction": "lower", "tolerance": 1}]
        lossy = lambda size: self.noisy(20, 10, 5, 2, lambda case: size if case == "c0" else 0)
        self.assertEqual(lossy(0)["guardrail_watch"], [])
        unclear = lossy(2)
        self.assertEqual((unclear["decision"], [row["case"] for row in unclear["guardrail_watch"]]), ("eligible", ["c0"]))
        blocked = lossy(9)
        self.assertEqual(blocked["decision"], "inconclusive")
        self.assertIn("c0", blocked["reasons"][0])


if __name__ == "__main__":
    unittest.main()
