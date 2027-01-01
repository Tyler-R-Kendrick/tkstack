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

    def digest(self, name):
        return hashlib.sha256((self.root / name).read_bytes()).hexdigest()

    def regrade(self):
        """Copy both sides under a new rubric."""
        spec = {**copy.deepcopy(self.spec), "contract": "c" * 64, "evaluator": "d" * 64}
        sides = copy.deepcopy((self.baseline, self.candidate))
        for row in sum(sides, []):
            row.update(contract=spec["contract"], evaluator=spec["evaluator"])
        return lambda: evaluation.regrade_matrix(self.spec, spec, self.baseline, self.candidate, *sides, self.root), sides[1]

    def row(self, which, name, score):
        submission = "base-submission" if which == "baseline" else "fixed-submission"
        return {
            **self.spec[which], "contract": self.spec["contract"],
            "evaluator": self.spec["evaluator"], "case": "invalid-last-field", "rep": 0,
            "status": "completed", "gates": {"valid-submit": True},
            "metrics": {"recovery": score}, "work_count": 1,
            "qualitative": {"recovery": {"rating": score, "evidence": [name], "rationale": "Observed interaction"}},
            "artifacts": [{"path": name, "sha256": self.digest(name)}],
            "case_sha256": self.digest("case-input"),
            "case_artifact": {"path": "case-input", "sha256": self.digest("case-input")},
            "submission_artifacts": [{"path": submission, "sha256": self.digest(submission)}],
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

    def test_required_gate_binds_both_sides(self):
        self.candidate[0]["gates"]["valid-submit"] = False
        self.assertEqual(self.compare()["decision"], "reject")
        self.candidate[0]["gates"]["valid-submit"] = True
        self.baseline[0]["gates"]["valid-submit"] = False
        self.assertEqual(self.compare()["decision"], "inconclusive")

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
                         # Different work is not a valid comparison.
                         lambda x: x[0].update(work_count=2),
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

    def test_guardrail_regression_rejects_quality_gain(self):
        self.spec["guardrails"] = [{"metric": "latency", "direction": "lower", "tolerance": 2}]
        self.baseline[0]["metrics"]["latency"] = 100
        self.candidate[0]["metrics"]["latency"] = 103
        self.assertEqual(self.compare()["decision"], "reject")
        self.candidate[0]["metrics"]["latency"] = 101
        self.assertEqual(self.compare()["decision"], "eligible")
        # Another case cannot hide it.
        self.spec["assignments"].append({"case": "other", "rep": 0})
        for rows, latency in ((self.baseline, 100), (self.candidate, 97)):
            rows.append({**copy.deepcopy(rows[0]), "case": "other"})
            rows[1]["metrics"]["latency"] = latency
        self.candidate[0]["metrics"]["latency"] = 103
        result = self.compare()
        self.assertNotEqual(result["decision"], "eligible")
        self.assertIn("invalid-last-field", " ".join(result["reasons"]))

    def test_new_measurement_regrades_same_artifacts_in_four_cells(self):
        matrix, new_fixed = self.regrade()
        (self.root / "new-grade").write_text("new evaluator gives rating 4")
        new_fixed[0]["artifacts"] = [{"path": "new-grade", "sha256": self.digest("new-grade")}]
        new_fixed[0]["metrics"]["recovery"] = 4
        new_fixed[0]["qualitative"]["recovery"].update(rating=4, evidence=["new-grade"])
        result = matrix()
        self.assertEqual(result["decision"], "complete")
        self.assertEqual(result["old"]["target"]["gain"], 2)
        self.assertEqual(result["new"]["target"]["gain"], 3)
        (self.root / "other.txt").write_text("substitution")
        new_fixed[0]["submission_artifacts"] = [{"path": "other.txt", "sha256": hashlib.sha256(b"substitution").hexdigest()}]
        self.assertEqual(matrix()["decision"], "inconclusive")

    def test_regrade_rejects_changed_or_missing_case_and_submission_evidence(self):
        for change in (lambda row: row.update(case_sha256="e" * 64), lambda row: row.pop("case_sha256"),
                       lambda row: row.pop("case_artifact"),
                       lambda row: (self.root / "case-input").write_text("mutated fixture")):
            matrix, after = self.regrade()
            self.assertEqual(matrix()["decision"], "complete")
            change(after[0])
            self.assertEqual(matrix()["decision"], "inconclusive")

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
        self.assertEqual(self.noisy(20, 10, 5, 4)["decision"], "eligible")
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

    def test_early_look_accepts_only_registered_complete_prefixes(self):
        self.noisy(20, 10, 5, 2)
        self.spec["looks"] = [2, 3]
        upto = lambda reps: [[row for row in rows if row["rep"] < reps] for rows in (self.baseline, self.candidate)]
        self.assertEqual(evaluation.compare(self.spec, *upto(2), self.root)["decision"], "eligible")
        self.assertIn("coverage", evaluation.compare(self.spec, *upto(4), self.root)["reasons"][0])
        before, after = upto(2)
        self.assertEqual(evaluation.compare(self.spec, before, after[1:], self.root)["decision"], "inconclusive")
        for row in self.candidate:
            row["metrics"]["recovery"] -= 5
        # A weak early look is not a final verdict on the candidate.
        self.assertEqual(evaluation.compare(self.spec, before, after, self.root)["decision"], "inconclusive")
        self.assertEqual(self.compare()["decision"], "reject")
        for looks in ([1], [3, 2], [10], [2, 2], [True]):
            with self.assertRaisesRegex(ValueError, "looks"):
                evaluation.compare({**self.spec, "looks": looks}, before, after, self.root)

    def test_all_looks_together_keep_the_declared_error(self):
        helper = evaluation._helper
        for probability, df, published in ((0.975, 1, 12.706), (0.995, 1, 63.657), (0.995, 2, 9.925),
                                           (0.9995, 10, 4.587), (0.99, 30, 2.457)):
            self.assertAlmostEqual(helper.t_quantile(probability, df), published, delta=0.001)
        # Each look must widen its interval to its share of the 2.5% error.
        for reps, share in ((2, 0.175), (4, 0.65)):
            plain = self.noisy(20, reps, 5, 2)["gain_noise_half_width"]
            self.noisy(20, 4, 5, 2)
            rows = [[row for row in side if row["rep"] < reps] for side in (self.baseline, self.candidate)]
            split = evaluation.compare({**self.spec, "looks": [2, 3]}, *rows, self.root)["gain_noise_half_width"]
            level = lambda part: helper.t_quantile(1 - 0.025 * part, 20 * (reps - 1))
            self.assertAlmostEqual(split / plain, level(share) / level(1), places=6)
        self.assertTrue(all(helper.t_critical(df) >= helper.t_quantile(0.975, df) for df in range(1, 200)))

    def test_fresh_trials_alone_decide_a_suspected_guardrail_loss(self):
        self.spec["guardrails"] = [{"metric": "latency", "direction": "lower", "tolerance": 1}]
        self.noisy(20, 10, 5, 0.5, lambda case: 0.8 if case == "c0" else 0)
        self.assertEqual(self.compare()["decision"], "eligible")
        self.spec["guardrail_retests"] = 4
        pending = self.compare()
        self.assertEqual((pending["decision"], pending["retest"]), ("inconclusive", ["c0"]))

        def retested(loss):
            sides = []
            for rows, shift in ((self.baseline, 0), (self.candidate, loss)):
                first = next(row for row in rows if row["case"] == "c0")
                fresh = [{**first, "rep": 10 + index, "metrics": {**first["metrics"], "latency": 100 + shift}}
                         for index in range(4)]
                sides.append(rows + fresh)
            return sides

        cleared = evaluation.compare(self.spec, *retested(0), self.root)
        self.assertEqual((cleared["decision"], cleared["guardrail_retests"][0]["passed"]), ("eligible", True))
        self.assertGreater(cleared["guardrail_detectable_loss"]["latency"], 1)
        self.assertEqual(evaluation.compare(self.spec, *retested(3), self.root)["decision"], "reject")
        before, after = retested(0)
        self.assertEqual(evaluation.compare(self.spec, before, after[:-1], self.root)["decision"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
