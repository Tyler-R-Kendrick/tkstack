"""End-to-end behavior of the scoped Git experiment entry point."""
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/hill-climb/scripts/experiment.py"


class ExperimentIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.source = self.directory / "source"
        self.source.mkdir()
        self.git("init", "-q")
        (self.source / "product.txt").write_text("loses fields")
        self.git("add", "product.txt")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "initial")
        self.base = self.git("rev-parse", "HEAD")
        self.contract = self.directory / "contract.txt"
        self.contract.write_text("preserve all fields")
        self.grader = self.directory / "grader.py"
        self.grader.write_text(
            "import json\nfrom pathlib import Path\n"
            "text = Path('product.txt').read_text()\n"
            "print(json.dumps({'gates': {'submit': True}, "
            "'metrics': {'recovery': 3 if text == 'preserves fields' else 1}, "
            "'work_count': 1}))\n"
        )
        self.root = self.directory / "experiment"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.source), *args], text=True).strip()

    def test_separate_evaluation_harness_is_rejected_before_initialization(self):
        request = self.directory / 'alternate.json'
        request.write_text(json.dumps({'action': 'init', 'root': str(self.root),
                                       'backend': {'kind': 'harbor'}}))
        result = subprocess.run([sys.executable, str(SCRIPT), '--request', str(request)],
                                text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('separate evaluation harness', result.stderr)
        self.assertFalse(self.root.exists())

    def _prepare(self, action, fields):
        if action not in ("init", "revise", "calibration-run"):
            return fields
        fields = dict(fields)
        grader = Path(fields["evaluator_file"])
        marker = "# fixture-verifier-attestation\n"
        body = grader.read_text()
        if not body.startswith(marker):
            grader.write_text(marker + '''import builtins as _b, hashlib as _h, json as _j, sys as _s
from pathlib import Path as _P
def print(*args, **kwargs):
    if len(args) == 1:
        try:
            data = _j.loads(args[0])
            if isinstance(data, dict) and 'gates' in data:
                data['case_sha256'] = _h.sha256(_P(_s.argv[-1]).read_bytes()).hexdigest()
                data['gates']['preserves'] = _P('product.txt').read_text() == 'preserves fields'
                args = (_j.dumps(data),)
        except (ValueError, TypeError):
            pass
    return _b.print(*args, **kwargs)
''' + body)
        fields["trusted_interpreter"] = sys.executable
        entry = fields["registry"]["check"]
        args = list(entry["argv"])
        if "{{case_file}}" not in args:
            args.append("{{case_file}}")
        fields["registry"] = {"check": {"argv": args, "cwd": entry["cwd"]}}
        if action == "calibration-run":
            return fields
        if action == "init":
            evaluation = fields["evaluation"]
            confirmation = fields.get("confirmation")
        else:
            with sqlite3.connect(self.root / "ledger.sqlite3") as db:
                path = db.execute("SELECT path FROM controller_config WHERE id=1").fetchone()[0]
            current = json.loads((self.root / path).read_text())
            evaluation = fields.get("evaluation", current["evaluation"])
            confirmation = fields.get("confirmation", current.get("confirmation"))
        cases = evaluation.get("cases", [evaluation.get("case")])
        cases = [case for case in cases if isinstance(case, str)]
        if isinstance(confirmation, dict):
            cases += confirmation["cases"]
        files = {}
        for case in cases:
            path = self.directory / ("case-" + hashlib.sha256(case.encode()).hexdigest())
            if not path.exists():
                path.write_text(case)
            files[case] = str(path)
        fields["case_files"] = files
        return fields

    def call(self, action, **fields):
        fields = self._prepare(action, fields)
        request = self.directory / "request.json"
        request.write_text(json.dumps({"action": action, "root": str(self.root), **fields}))
        result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(request)],
                                text=True, capture_output=True)
        if result.returncode:
            self.fail(f"{action} failed: {result.stderr}")
        return json.loads(result.stdout)


    def confirmation_setup(self, max_trials=4):
        self._init("confirm", max_trials, registry=self._check_registry("{{case}}"),
                   evaluation=self._gate("selection"),
                   confirmation={"cases": ["holdout"], "repetitions": 1})
        frozen = self._fixed()
        self.call("compare", arm="fix", baseline=["old"], candidate=["new"], decision="pick")
        return frozen

    def refusal(self, action, **fields):
        """Return the message of a request that must fail."""
        fields = self._prepare(action, fields)
        request = self.directory / "failed-request.json"
        request.write_text(json.dumps({"action": action, "root": str(self.root), **fields}))
        result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(request)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def _check_registry(self, *suffix):
        return {"check": {"argv": [sys.executable, str(self.grader), *suffix], "cwd": "."}}

    def _gate(self, *cases, **extra):
        return {"cases": list(cases) or ["one"], "repetitions": 1, "required_gates": ["submit"],
                "metric": "recovery", "direction": "higher", "min_gain": 1,
                "noise_floor": 0, "deterministic": True, **extra}

    assert_call_fails = refusal

    def _init(self, experiment, trials=2, **extra):
        fields = dict(source=str(self.source), experiment=experiment, base=self.base,
                      paths=["product.txt"], target="check", registry=self._check_registry(),
                      contract_file=str(self.contract), evaluator_file=str(self.grader),
                      evaluation=self._gate(), max_trials=trials, max_tokens=0)
        fields.update(extra)
        self.call("init", **fields)

    def _fixed(self):
        frozen = self._arm("fix", "preserves fields")
        self.call("run", side="baseline", rep=0, run_key="old")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="new")
        return frozen

    def _calibration(self, grader, registry):
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            path = db.execute("SELECT path FROM controller_config WHERE id=1").fetchone()[0]
        config = json.loads((self.root / path).read_text())
        case = config["evaluation"]["cases"][0]
        commit = subprocess.check_output(["git", "--git-dir", str(self.root / "repo.git"),
            "rev-parse", f"refs/heads/exp/{config['experiment']}/fix"], text=True).strip()
        for key, revision in (("cal-bad", self.base), ("cal-good", commit)):
            self.call("calibration-run", run_key=key, commit=revision, case=case,
                      case_file=config["case_files"][case]["path"], evaluator_file=str(grader), registry=registry)
        return [{"id": "good", "run_key": "cal-good", "gate": "preserves", "expected": True,
                 "metrics": {"recovery": 3}},
                {"id": "bad", "run_key": "cal-bad", "gate": "preserves", "expected": False,
                 "metrics": {"recovery": 1}}]

    def test_confirmation_locks_winner_and_requires_disjoint_trials(self):
        frozen = self.confirmation_setup()
        self.assert_call_fails("promote", arm="fix", decision="pick")
        self.call("select", decision="pick")
        self.assert_call_fails("retire", arm="fix", expected=frozen["commit"], writers_stopped=True)
        self.assert_call_fails("run", side="baseline", rep=0, run_key="extra")
        self.assert_call_fails("compare", arm="fix", baseline=["old"], candidate=["new"], decision="extra")
        self.assert_call_fails("run", side="baseline", split="confirmation", case="selection", rep=0, run_key="bad")
        self.assert_call_fails("run", side="candidate", arm="other", split="confirmation", rep=0, run_key="wrong")
        self.assert_call_fails("freeze", arm="fix", message="change", writers_stopped=True)
        self.call("run", side="baseline", split="confirmation", rep=0, run_key="hold-old")
        self.assert_call_fails("run", side="baseline", split="confirmation", rep=0, run_key="repeat")
        self.call("run", side="candidate", arm="fix", split="confirmation", rep=0, run_key="hold-new")
        self.assertEqual(self.call("confirm", baseline=["hold-old"], candidate=["hold-new"])["decision"], "eligible")
        self.assert_call_fails("run", side="baseline", split="confirmation", rep=0, run_key="again")
        self.assertEqual(self.call("promote", arm="fix", decision="pick")["commit"], frozen["commit"])
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 4)

    def test_confirmation_cases_must_be_disjoint(self):
        error = self.assert_call_fails("init", source=str(self.source), experiment="overlap", base=self.base,
                  paths=["product.txt"], target="check",
                  registry=self._check_registry("{{case}}"),
                  contract_file=str(self.contract), evaluator_file=str(self.grader),
                  evaluation=self._gate("same"),
                  confirmation={"cases": ["same"], "repetitions": 1},
                  max_trials=4, max_tokens=0)
        self.assertIn("disjoint", error)

    def test_revision_before_selection_cannot_relabel_holdout(self):
        self.confirmation_setup(max_trials=6)
        current = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        self.call("feedback", id="scope", observation="adjust cases", interpretation="check history",
                  counterexample="leaked holdout", old_contract=current, new_contract=current, changes=["cases"])
        registry = {"check": {"argv": [sys.executable, str(self.grader), "{{case}}"], "cwd": "."}}
        calibration = self._calibration(self.grader, registry)
        evaluation = self._gate("holdout", candidate_only_gates=["preserves"])
        error = self.assert_call_fails("revise", feedback="scope", contract_file=str(self.contract),
            evaluator_file=str(self.grader), registry=registry, evaluation=evaluation, calibration=calibration)
        self.assertIn("selection and confirmation cases contain the same input bytes", error)

    def test_promoted_generation_requires_fresh_confirmation(self):
        self.confirmation_setup(max_trials=10)
        self.call("select", decision="pick")
        self.call("run", side="baseline", split="confirmation", rep=0, run_key="hold-old")
        self.call("run", side="candidate", arm="fix", split="confirmation", rep=0, run_key="hold-new")
        self.call("confirm", baseline=["hold-old"], candidate=["hold-new"])
        self.call("promote", arm="fix", decision="pick")
        self.assert_call_fails("run", side="baseline", rep=0, run_key="next-old")
        current = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        self.call("feedback", id="next", observation="new round", interpretation="fresh holdout",
                  counterexample="previously used", old_contract=current, new_contract=current, changes=["cases"])
        registry = {"check": {"argv": [sys.executable, str(self.grader), "{{case}}"], "cwd": "."}}
        calibration = self._calibration(self.grader, registry)
        calibration = [{key: value for key, value in row.items() if key != "metrics"} for row in calibration]
        evaluation = self._gate("selection", candidate_only_gates=["preserves"])
        args = dict(feedback="next", contract_file=str(self.contract), evaluator_file=str(self.grader),
                    registry=registry, calibration=calibration, evaluation=evaluation)
        self.assert_call_fails("revise", **args, confirmation={"cases": ["holdout"], "repetitions": 1})
        self.assert_call_fails("revise", **args, confirmation={"cases": ["selection"], "repetitions": 1})
        revised = self.call("revise", **args, confirmation={"cases": ["fresh"], "repetitions": 1})
        self.assertEqual(revised["calibration"]["scope"], {"kind": "gate", "name": "preserves"})
        self.assertTrue(revised["calibration"]["gate_qualified"])
        self.assertFalse(revised["calibration"]["score_anchors_required"])
        self.call("run", side="baseline", rep=0, run_key="next-old")

    def test_revision_rechecks_case_binding(self):
        self.confirmation_setup(max_trials=6)
        current = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        self.call("feedback", id="args", observation="more cases", interpretation="bind inputs",
                  counterexample="same input repeated", old_contract=current, new_contract=current, changes=["cases"])
        registry = {"check": {"argv": [sys.executable, str(self.grader)], "cwd": "."}}
        calibration = self._calibration(self.grader, registry)
        evaluation = self._gate("one", "two", candidate_only_gates=["preserves"])
        error = self.assert_call_fails("revise", feedback="args", contract_file=str(self.contract),
            evaluator_file=str(self.grader), registry=registry, evaluation=evaluation, calibration=calibration)
        self.assertIn("multi-case targets must pass {{case}}", error)

    def test_failed_confirmation_requires_fresh_cases_with_same_budget(self):
        self.grader.write_text(
            "import json,sys\nfrom pathlib import Path\n"
            "good = Path('product.txt').read_text() == 'preserves fields'\n"
            "case = sys.argv[1]\n"
            "print(json.dumps({'gates': {'submit': case != 'holdout' or not good}, "
            "'metrics': {'recovery': 3 if good else 1}, 'work_count': 1}))\n")
        self.confirmation_setup(max_trials=10)
        self.call("select", decision="pick")
        self.assert_call_fails("confirm", baseline=["old"], candidate=["new"])
        self.call("run", side="baseline", split="confirmation", rep=0, run_key="h-old")
        self.call("run", side="candidate", arm="fix", split="confirmation", rep=0, run_key="h-new")
        self.assertEqual(self.call("confirm", baseline=["h-old"], candidate=["h-new"])["decision"], "reject")
        self.assertEqual(self.call("status")["confirmation"]["decision"], "reject")
        self.assert_call_fails("promote", arm="fix", decision="pick")
        self.assert_call_fails("run", side="baseline", split="confirmation", rep=0, run_key="retry")
        revised = self.directory / "contract-next.txt"
        revised.write_text("updated recovery contract")
        old = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        new = hashlib.sha256(revised.read_bytes()).hexdigest()
        self.call("feedback", id="F2", observation="holdout failed", interpretation="recheck",
                  counterexample="holdout regression", old_contract=old, new_contract=new,
                  changes=["contract"])
        registry = {"check": {"argv": [sys.executable, str(self.grader), "{{case}}"], "cwd": "."}}
        calibration = self._calibration(self.grader, registry)
        evaluation = self._gate("selection", candidate_only_gates=["preserves"])
        args = dict(feedback="F2", contract_file=str(revised), evaluator_file=str(self.grader),
                    registry=registry, evaluation=evaluation, calibration=calibration)
        self.assert_call_fails("revise", **args, confirmation={"cases": ["holdout"], "repetitions": 1})
        self.call("revise", **args, confirmation={"cases": ["fresh"], "repetitions": 1})
        self.call("run", side="baseline", rep=0, run_key="rev-old")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="rev-new")
        self.call("compare", arm="fix", baseline=["rev-old"], candidate=["rev-new"], decision="rev-pick")
        self.call("select", decision="rev-pick")
        self.call("run", side="baseline", split="confirmation", rep=0, run_key="fresh-old")
        self.call("run", side="candidate", arm="fix", split="confirmation", rep=0, run_key="fresh-new")
        self.assertEqual(self.call("confirm", baseline=["fresh-old"], candidate=["fresh-new"])["decision"], "eligible")
        self.call("promote", arm="fix", decision="rev-pick")
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 10)

    def test_reserve_supports_search_reopen_and_repeated_promotion(self):
        self.grader.write_text(
            "import json,sys\nfrom pathlib import Path\n"
            "shown, real = map(int, Path('product.txt').read_text().split())\n"
            "value = real if sys.argv[1].startswith('hold') else shown\n"
            "print(json.dumps({'gates': {'submit': shown != 99}, 'metrics': {'recovery': value}, 'work_count': 1}))\n")
        (self.source / "product.txt").write_text("0 0")
        self._commit_scores()
        self._init("reserve", 60, registry=self._check_registry("{{case}}"), evaluation=self._gate(*"abcdefgh"),
                   confirmation={"cases": ["hold1", "hold2", "hold3"], "repetitions": 1, "per_round": 1})

        def freeze(**arms):
            for arm, text in arms.items():
                made = self.call("allocate", arm=arm)
                (Path(made["worktree"]) / "product.txt").write_text(text)
                self.call("freeze", arm=arm, message=arm, writers_stopped=True)

        def climb(arms, decision, case):
            while (step := self.call("next", arms=arms))["trials"]:
                self.assertEqual(self.call("parallel", batch=decision + str(len(step["trials"])) + step["trials"][0]["case"],
                                           max_workers=4, trials=step["trials"])["status"], "complete")
            ready = step["ready"][0]
            self.assertEqual(self.call("compare", decision=decision, **ready)["decision"], "eligible")
            self.call("select", decision=decision)
            self.assert_call_fails("reopen")
            runs = {"baseline": decision + "-b", "candidate": decision + "-c"}
            for side, key in runs.items():
                self.call("run", side=side, arm=ready["arm"], split="confirmation", case=case, rep=0, run_key=key)
            return ready["arm"], step, self.call("confirm", **{side: [key] for side, key in runs.items()})["decision"]

        freeze(overfit="9 0", real="5 5", weak="2 2", broken="99 99")
        arms = ["overfit", "real", "weak", "broken"]
        winner, step, verdict = climb(arms, "one", "hold1")
        self.assertEqual((winner, verdict), ("overfit", "reject"))
        self.assertEqual({arm: item["reason"].split()[0] for arm, item in step["dropped"].items()},
                         {"broken": "required", "weak": "behind"})
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 3 * 8 + 4 + 4 + 2)
        self.call("reopen")
        self.assertIn("already failed confirmation", self.refusal("select", decision="one"))
        self.assertEqual(climb(arms[1:], "two", "hold2")[::2], ("real", "eligible"))
        self.call("promote", arm="real", decision="two")
        freeze(better="8 8")
        self.assertEqual(climb(["better"], "three", "hold3")[::2], ("better", "eligible"))
        self.call("promote", arm="better", decision="three")
        log = self.call("history")
        self.assertEqual({row["arm"]: (row["confirmation"], row["promoted"]) for row in log["attempts"]},
                         {"overfit": ("reject", False), "real": ("eligible", True), "better": ("eligible", True),
                          "weak": ("not run", False), "broken": ("not run", False)})
        self.assertNotIn("hold", json.dumps(log["attempts"]))
        self.assertIn("reserve is exhausted", self.refusal("next", arms=["better"]))

    def test_stochastic_search_stops_early_and_retests_a_suspected_loss(self):
        self.grader.write_text(
            "import json,sys\nfrom pathlib import Path\n"
            "gain, loss = map(float, Path('product.txt').read_text().split())\n"
            "print(json.dumps({'gates': {'submit': True}, 'work_count': 1,\n"
            " 'metrics': {'recovery': gain, 'safety': -loss if sys.argv[1] == 'a' else 0}}))\n")
        (self.source / "product.txt").write_text("0 0")
        self._commit_scores()
        rule = self._gate(*"abcdefgh", repetitions=3, deterministic=False, noise_floor=0.1, guardrail_retests=2,
                          guardrails=[{"metric": "safety", "direction": "higher", "tolerance": 0.5}])
        self._init("early", 60, registry=self._check_registry("{{case}}"), evaluation=rule)
        for arm, text in {"harmful": "9 0.6", "useful": "5 0.4"}.items():
            self._arm(arm, text)
        batches = []

        def measure(*arms):
            while (step := self.call("next", arms=list(arms)))["trials"]:
                batches.append([(trial.get("arm"), trial["case"], trial["rep"]) for trial in step["trials"]])
                self.call("parallel", batch=f"batch{len(batches)}", max_workers=4, trials=step["trials"])
            return step

        # Two of three repetitions suffice, and only the suspicious case is retried.
        self.assertIn("safety regressed for case a", measure("harmful", "useful")["dropped"]["harmful"]["reason"])
        self.assertEqual(batches[-1], [(None, "a", 3), (None, "a", 4), ("harmful", "a", 3), ("harmful", "a", 4)])
        ready = measure("useful")["ready"][0]
        self.assertEqual(batches[-1], [("useful", "a", 3), ("useful", "a", 4)])
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 3 * (2 * 8 + 2))
        looks = [self.root / "runs" / f"{key}.json" for key in ready["candidate"]]
        planned = [path.stem for path in looks if json.loads(path.read_text())["rep"] < 3]
        hidden = self.refusal("compare", decision="hidden", **{**ready, "candidate": planned})
        self.assertIn("leaves out finished guardrail retests", hidden)
        self.assertEqual(self.call("compare", decision="won", **ready)["decision"], "eligible")

    def test_same_contract_evaluator_revision_rebaselines_old_runs(self):
        self._init("same", 6)
        self._fixed()
        old = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        self.call("feedback", id="F3", observation="evaluation omitted a case",
                  interpretation="improve evaluator", counterexample="faulty result", old_contract=old,
                  new_contract=old, changes=["evaluator"])
        revised = self.directory / "grader-next.py"
        revised.write_text(self.grader.read_text() + "# revised evaluator\n")
        registry = {"check": {"argv": [sys.executable, str(revised)], "cwd": "."}}
        calibration = self._calibration(revised, registry)
        evaluation = self._gate("one", candidate_only_gates=["preserves"])
        self.call("revise", feedback="F3", contract_file=str(self.contract), evaluator_file=str(revised),
                  registry=registry, evaluation=evaluation, calibration=calibration)
        self.assert_call_fails("compare", arm="fix", baseline=["old"], candidate=["new"], decision="old-runs")
        self.call("run", side="baseline", rep=0, run_key="next-old")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="next-new")
        self.assertEqual(self.call("compare", arm="fix", baseline=["next-old"], candidate=["next-new"],
                                   decision="next")["decision"], "eligible")
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 6)

    def test_finalist_cannot_change_after_selection(self):
        self.confirmation_setup()
        self.call("select", decision="pick")
        worktree = self.root / "worktrees" / "confirm" / "fix"
        (worktree / "product.txt").write_text("changed after selection")
        subprocess.run(["git", "-C", str(worktree), "add", "product.txt"], check=True)
        subprocess.run(["git", "-C", str(worktree), "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", "commit", "-qm", "alter"], check=True)
        self.assert_call_fails("run", side="candidate", arm="fix", split="confirmation", rep=0, run_key="changed")

    def test_duplicate_json_requests_are_rejected(self):
        request = self.directory / "duplicate.json"
        request.write_text('{"action":"status","action":"init","root":"unused"}')
        result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(request)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Duplicate JSON field", result.stderr)

    def test_missing_ledger_read_does_not_create_file(self):
        self.root.mkdir()
        self.assert_call_fails("status")
        self.assertFalse((self.root / "ledger.sqlite3").exists())

    def test_feature_experiment_and_evidence_revalidation(self):
        self._init("recovery", evaluation=self._gate("invalid-field"))
        frozen = self._arm("fix", "preserves fields")
        self.call("run", side="baseline", rep=0, run_key="old")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="new")
        compared = self.call("compare", arm="fix", baseline=["old"], candidate=["new"],
                             decision="choice")
        self.assertEqual(compared["decision"], "eligible")
        promoted = self.call("promote", arm="fix", decision="choice")
        self.assertEqual(promoted["commit"], frozen["commit"])
        (self.root / "promotions" / "choice.completed.json").unlink()
        self.assertEqual(self.call("recover", decision="choice")["state"], "completed")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.assertEqual((self.source / "product.txt").read_text(), "loses fields")
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 2)

    def test_feedback_revision_rebaselines_and_uses_same_trial_budget(self):
        self.grader.write_text(
            "import json\nprint(json.dumps({'gates': {'submit': True}, "
            "'metrics': {'recovery': 1}, 'work_count': 1}))\n")
        self._init("feedback", 6, evaluation=self._gate("invalid-field"))
        source_identity = self._arm("fix", "preserves fields")
        twin = self.call("allocate", arm="twin")
        (Path(twin["worktree"]) / "product.txt").write_text("preserves fields")
        target_identity = self.call("freeze", arm="twin", message="twin", writers_stopped=True)
        self.assertEqual(source_identity["tree"], target_identity["tree"])
        self.assertNotEqual(source_identity["commit"], target_identity["commit"])
        self.call("run", side="baseline", rep=0, run_key="old-a")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="old-b")
        old = self.call("compare", arm="twin", baseline=["old-a"], candidate=["old-b"], decision="old")
        self.assertEqual(old["decision"], "reject")
        revised_contract = self.directory / "contract-v2.txt"
        revised_contract.write_text("preserve valid entries and explain correction")
        revised_grader = self.directory / "grader-v2.py"
        revised_grader.write_text(
            "import json\nfrom pathlib import Path\n"
            "good = Path('product.txt').read_text() == 'preserves fields'\n"
            "print(json.dumps({'gates': {'submit': True, 'preserves': good}, "
            "'metrics': {'recovery': 3 if good else 1}, 'work_count': 1}))\n")
        old_hash = hashlib.sha256(self.contract.read_bytes()).hexdigest()
        new_hash = hashlib.sha256(revised_contract.read_bytes()).hexdigest()
        self.call("feedback", id="F1", observation="I must re-enter valid fields",
                  interpretation="Preserve valid entries", counterexample="Shorter flow drops values",
                  old_contract=old_hash, new_contract=new_hash, changes=["recovery rubric"])
        new_evaluation = self._gate("invalid-field", candidate_only_gates=["preserves"])
        registry = {"check": {"argv": [sys.executable, str(revised_grader)], "cwd": "."}}
        calibration = self._calibration(revised_grader, registry)
        self.call("revise", feedback="F1", contract_file=str(revised_contract),
                  evaluator_file=str(revised_grader),
                  registry=registry,
                  evaluation=new_evaluation,
                  calibration=calibration)
        self.call("run", side="baseline", rep=0, run_key="new-a")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="new-b")
        new = self.call("compare", arm="twin", baseline=["new-a"], candidate=["new-b"], decision="new")
        self.assertEqual(new["decision"], "eligible")
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            config_path = db.execute("SELECT path FROM controller_config WHERE id=1").fetchone()[0]
        case_path = Path(json.loads((self.root / config_path).read_text())["case_files"]["invalid-field"]["path"])
        case_bytes = case_path.read_bytes()
        case_path.unlink()
        capture = self.call("regrade-capture", capture="feedback-matrix", old_decision="old", new_decision="new")
        self.assertEqual(capture["result"]["decision"], "complete")
        self.assertEqual(capture["result"]["old"]["decision"], "reject")
        self.assertEqual(capture["result"]["new"]["decision"], "eligible")
        matrix = json.loads(Path(capture["matrix"]).read_text())
        provenance = matrix["new_candidate"][0]["provenance"]
        self.assertEqual(provenance["source"], source_identity)
        self.assertEqual(provenance["kind"], "same-tree")
        self.assertEqual(matrix["new_candidate"][0]["commit"], target_identity["commit"])
        self.assertTrue(matrix["new_candidate"][0]["submission_artifacts"][0]["path"].endswith(
            source_identity["commit"] + ".tar"))
        self.assertNotEqual(matrix["old_candidate"][0]["artifacts"], matrix["new_candidate"][0]["artifacts"])
        self.assertEqual(matrix["old_candidate"][0]["submission_artifacts"], matrix["new_candidate"][0]["submission_artifacts"])
        submission_path = self.root / matrix["old_candidate"][0]["submission_artifacts"][0]["path"]
        with tarfile.open(submission_path) as archive:
            self.assertEqual(archive.extractfile("product.txt").read(), b"preserves fields")
        self.assertEqual(self.call("regrade", **matrix)["decision"], "complete")
        original_archive = submission_path.read_bytes()
        submission_path.write_bytes(b"tampered")
        self.assertEqual(self.call("regrade", **matrix)["decision"], "inconclusive")
        submission_path.write_bytes(original_archive)
        case_path.write_bytes(case_bytes)
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 6)
        self.assertEqual(self.call("promote", arm="twin", decision="new")["commit"],
                         self.call("status")["integration"])

    def test_second_round_uses_current_champion_and_budget(self):
        self.grader.write_text(
            "import json\nfrom pathlib import Path\n"
            "value = int(Path('product.txt').read_text())\n"
            "print(json.dumps({'gates': {'submit': True}, "
            "'metrics': {'recovery': value}, 'work_count': 1}))\n")
        (self.source / "product.txt").write_text("0")
        self.git("add", "product.txt")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "numeric")
        self.base = self.git("rev-parse", "HEAD")
        self._init("rounds", 4)
        champion = self.base
        for i in (1, 2):
            arm = self.call("allocate", arm=f"round{i}")
            self.assertEqual(arm["identity"]["commit"], champion)
            (Path(arm["worktree"]) / "product.txt").write_text(str(i))
            candidate = self.call("freeze", arm=f"round{i}", message=f"Round {i}", writers_stopped=True)
            self.call("run", side="baseline", rep=0, run_key=f"base{i}")
            self.call("run", side="candidate", arm=f"round{i}", rep=0, run_key=f"candidate{i}")
            result = self.call("compare", arm=f"round{i}", baseline=[f"base{i}"],
                               candidate=[f"candidate{i}"], decision=f"decision{i}")
            self.assertEqual(result["decision"], "eligible")
            champion = self.call("promote", arm=f"round{i}", decision=f"decision{i}")["commit"]
            self.assertEqual(champion, candidate["commit"])
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 4)

    def _recover_compared(self):
        self._init("recover")
        frozen = self._fixed()
        self.call("compare", arm="fix", baseline=["old"], candidate=["new"], decision="choose")
        return frozen

    def _commit_scores(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qam", "scores")
        self.base = self.git("rev-parse", "HEAD")

    def _arm(self, name, text):
        made = self.call("allocate", arm=name)
        (Path(made["worktree"]) / "product.txt").write_text(text)
        return self.call("freeze", arm=name, message=name, writers_stopped=True)

    def _write_intent(self, candidate):
        repo = ["git", "--git-dir", str(self.root / "repo.git")]
        digest = lambda path: hashlib.sha256((self.root / path).read_bytes()).hexdigest()
        intent = {"expected": self.base, "candidate": candidate["commit"], "state": "intent",
                  "expected_generation": subprocess.check_output(
                      [*repo, "rev-parse", "refs/tkstack/generation/recover"], text=True).strip(),
                  "new_generation": subprocess.run([*repo, "hash-object", "-w", "--stdin"], input="new generation",
                      text=True, capture_output=True, check=True).stdout.strip(),
                  "decision_sha256": digest("decisions/choose.json"), "config_sha256": digest("experiment.json")}
        payload = json.dumps(intent, sort_keys=True, separators=(",", ":"))
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            db.execute("CREATE TABLE controller_promotion_intents "
                       "(decision TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
            db.execute("INSERT INTO controller_promotion_intents VALUES (?, ?, ?)",
                       ("choose", payload, hashlib.sha256(payload.encode()).hexdigest()))
        (self.root / "promotions").mkdir()
        return intent, payload

    def test_recover_pretransaction_intent_revalidates_and_retries(self):
        candidate = self._recover_compared()
        intents = self.root / "promotions"
        intent, payload = self._write_intent(candidate)
        generation, new_generation = intent["expected_generation"], intent["new_generation"]
        # A crash between the database commit and readable file publication is recoverable.
        self.assertEqual(self.call("recover", decision="choose")["state"], "unresolved")
        self.assertEqual(json.loads((intents / "choose.json").read_text()), intent)
        (intents / "choose.json").write_text(json.dumps({**intent, "candidate": self.base}))
        self.assert_call_fails("recover", decision="choose", retry=True)
        (intents / "choose.json").write_text(json.dumps(intent))
        for key, value in (("expected", candidate["commit"]),
                           ("candidate", self.base),
                           ("expected_generation", new_generation),
                           ("new_generation", generation),
                           ("config_sha256", "0" * 64),
                           ("decision_sha256", "0" * 64)):
            changed = {**intent, key: value}
            tampered = json.dumps(changed, sort_keys=True, separators=(",", ":"))
            with sqlite3.connect(self.root / "ledger.sqlite3") as db:
                db.execute("UPDATE controller_promotion_intents SET payload=?, sha256=? WHERE decision='choose'",
                           (tampered, hashlib.sha256(tampered.encode()).hexdigest()))
            (intents / "choose.json").write_text(json.dumps(changed))
            self.assert_call_fails("recover", decision="choose", retry=True)
            self.assertEqual(self.call("status")["integration"], self.base)
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            db.execute("UPDATE controller_promotion_intents SET payload=?, sha256=? WHERE decision='choose'",
                       (payload, hashlib.sha256(payload.encode()).hexdigest()))
        (intents / "choose.json").write_text(json.dumps(intent))
        self.assertEqual(self.call("recover", decision="choose", retry=True)["state"], "completed")
        self.assertEqual(self.call("status")["integration"], candidate["commit"])

    def test_recovery_rejects_intent_not_bound_to_saved_decision(self):
        self._init("recover")
        good = self._arm("fix", "preserves fields")
        bad = self._arm("bad", "loses more fields")
        self.call("run", side="baseline", rep=0, run_key="old")
        self.call("run", side="candidate", arm="fix", rep=0, run_key="new")
        self.call("compare", arm="fix", baseline=["old"], candidate=["new"], decision="choose")
        intent, _ = self._write_intent(bad)
        (self.root / "promotions/choose.json").write_text(json.dumps(intent))
        self.assert_call_fails("recover", decision="choose", retry=True)
        self.assertEqual(self.call("status")["integration"], self.base)
        self.assertNotEqual(good["commit"], bad["commit"])

    def test_completed_recovery_rejects_changed_decision_and_config(self):
        self._recover_compared()
        self.call("promote", arm="fix", decision="choose")
        (self.root / "promotions/choose.completed.json").unlink()
        decision = self.root / "decisions/choose.json"
        original = decision.read_text()
        content = json.loads(original)
        content["arm"] = "other"
        decision.write_text(json.dumps(content))
        self.assert_call_fails("recover", decision="choose")
        decision.write_text(original)
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            old = db.execute("SELECT digest, path FROM controller_config WHERE id=1").fetchone()
            configuration = json.loads((self.root / old[1]).read_text())
            configuration["max_proposals"] = configuration.get("max_proposals", 5) + 1
            revised = self.root / "changed-config.json"
            revised.write_text(json.dumps(configuration))
            revised_digest = hashlib.sha256(revised.read_bytes()).hexdigest()
            db.execute("UPDATE controller_config SET digest=?, path=? WHERE id=1",
                       (revised_digest, revised.name))
        self.assert_call_fails("recover", decision="choose")
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            db.execute("UPDATE controller_config SET digest=?, path=? WHERE id=1", old)
        self.contract.write_text("altered contract")
        self.assert_call_fails("recover", decision="choose")

    def test_same_tree_reuse_keeps_the_measured_commit_in_decision(self):
        self._init("same-tree")
        identities = []
        for name in ("first", "second"):
            arm = self.call("allocate", arm=name)
            (Path(arm["worktree"]) / "product.txt").write_text("preserves fields")
            identities.append(self.call("freeze", arm=name, message=name, writers_stopped=True))
        self.assertEqual(identities[0]["tree"], identities[1]["tree"])
        self.assertNotEqual(identities[0]["commit"], identities[1]["commit"])
        self.call("run", side="baseline", rep=0, run_key="old")
        self.call("run", side="candidate", arm="first", rep=0, run_key="new")
        receipt_path = self.root / "runs" / "new.json"
        original = receipt_path.read_text()
        receipt = json.loads(original)
        receipt["result"]["commit"] = identities[1]["commit"]
        receipt_path.write_text(json.dumps(receipt))
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            event = db.execute("SELECT details FROM events WHERE run_key='new' AND operation='settle'").fetchone()
            details = json.loads(event[0])
            details["receipt_sha256"] = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
            db.execute("UPDATE events SET details=? WHERE run_key='new' AND operation='settle'",
                       (json.dumps(details),))
        self.assert_call_fails("compare", arm="second", baseline=["old"],
                               candidate=["new"], decision="bad-origin")
        receipt_path.write_text(original)
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            db.execute("UPDATE events SET details=? WHERE run_key='new' AND operation='settle'",
                       (event[0],))
        result = self.call("compare", arm="second", baseline=["old"],
                           candidate=["new"], decision="reuse")
        self.assertEqual(result["decision"], "eligible")
        saved = json.loads((self.root / "decisions/reuse.json").read_text())
        self.assertEqual(saved["candidate"][0]["commit"], identities[1]["commit"])
        self.assertEqual(saved["candidate"][0]["provenance"],
                         {"kind": "same-tree", "run_key": "new", "source": identities[0]})
        self.assertEqual(saved["baseline"][0]["provenance"]["kind"], "direct")
        self.assertEqual(self.call("promote", arm="second", decision="reuse")["commit"],
                         identities[1]["commit"])

    def test_multiple_cases_reach_the_registered_evaluator(self):
        self.grader.write_text(
            "import json, sys\nfrom pathlib import Path\n"
            "good = Path('product.txt').read_text() == 'preserves fields'\n"
            "print(json.dumps({'gates': {'submit': True}, 'metrics': "
            "{'recovery': (3 if good else 1) + (1 if sys.argv[1] == 'second' else 0)}, "
            "'work_count': 1}))\n")
        self._init("cases", 4, registry=self._check_registry("{{case}}"),
                   evaluation=self._gate("first", "second"))
        self._arm("fix", "preserves fields")
        for case in ("first", "second"):
            self.call("run", side="baseline", case=case, rep=0, run_key="old-" + case)
            self.call("run", side="candidate", arm="fix", case=case, rep=0, run_key="new-" + case)
        result = self.call("compare", arm="fix", baseline=["old-first", "old-second"],
                           candidate=["new-first", "new-second"], decision="choice")
        self.assertEqual(result["decision"], "eligible")
        self.assertEqual(result["target"]["independent_cases"], 2)

    def test_modified_receipt_cannot_inflate_result(self):
        self._init("receipts")
        self._fixed()
        receipt = self.root / "runs" / "new.json"
        record = json.loads(receipt.read_text())
        record["result"]["stdout"] = '{"gates":{"submit":true},"metrics":{"recovery":100},"work_count":1}'
        artifact = self.root / "evidence" / "new.json"
        artifact.write_text(record["result"]["stdout"])
        record["artifact_sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
        receipt.write_text(json.dumps(record))
        self.assertIn("settled ledger", self.refusal(
            "compare", arm="fix", baseline=["old"], candidate=["new"], decision="bad"))

    def test_manual_commit_outside_scope_cannot_be_trialed(self):
        self._init("scope")
        arm = self.call("allocate", arm="fix")
        worktree = Path(arm["worktree"])
        (worktree / "product.txt").write_text("preserves fields")
        (worktree / "OUTSIDE.txt").write_text("unauthorized")
        subprocess.run(["git", "-C", str(worktree), "add", "."], check=True)
        subprocess.run(["git", "-C", str(worktree), "-c", "user.name=T",
                        "-c", "user.email=t@example.invalid", "commit", "-qm", "outside"], check=True)
        self.assertIn("scoped freeze", self.refusal(
            "run", side="candidate", arm="fix", rep=0, run_key="bad"))
        self.assertEqual(self.call("status")["ledger"]["reserved_trials"], 0)

    def test_declared_evaluator_dependency_drift_stops_execution(self):
        dependency = self.directory / "fixture.txt"
        dependency.write_text("original")
        self._init("dependency", evaluator_dependencies=[str(dependency)])
        dependency.write_text("changed")
        self.assertIn("dependency changed", self.refusal("run", side="baseline", rep=0, run_key="bad"))
        self.assertEqual(self.call("status")["ledger"]["reserved_trials"], 0)

    def test_completed_receipt_can_recover_interrupted_settlement(self):
        self._init("run-recovery")
        self.call("run", side="baseline", rep=0, run_key="old")
        # Model the durable receipt having landed just before the settlement transaction.
        with sqlite3.connect(self.root / "ledger.sqlite3") as db:
            db.execute("DELETE FROM events WHERE experiment=? AND run_key=? AND operation='settle'",
                       ("run-recovery", "old"))
            db.execute("UPDATE runs SET status='dispatched', actual_tokens=NULL "
                       "WHERE experiment=? AND run_key=?", ("run-recovery", "old"))
        recovered = self.call("recover-run", run_key="old")
        self.assertEqual(recovered["status"], "settled")
        self.assertEqual(self.call("status")["ledger"]["settled_trials"], 1)

    def test_tampered_frozen_configuration_is_rejected(self):
        self._init("config", evaluation={"case": "one", "repetitions": 1, "required_gates": ["submit"],
                                         "metric": "recovery", "direction": "higher", "min_gain": 5,
                                         "noise_floor": 0, "deterministic": True})
        path = self.root / "experiment.json"
        config = json.loads(path.read_text())
        config["evaluation"]["min_gain"] = 1
        path.write_text(json.dumps(config))
        request = self.directory / "tamper.json"
        request.write_text(json.dumps({"action": "status", "root": str(self.root)}))
        result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(request)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("configuration changed", result.stderr)

    def test_compiled_skill_exposes_real_experiment_command(self):
        request = self.directory / "public.json"
        prepared = self._prepare("init", {
            "source": str(self.source),
            "experiment": "public", "base": self.base, "paths": ["product.txt"],
            "target": "check", "registry": {
                "check": {"argv": [sys.executable, str(self.grader)], "cwd": "."}},
            "contract_file": str(self.contract), "evaluator_file": str(self.grader),
            "evaluation": self._gate("one"),
            "max_trials": 2, "max_tokens": 0})
        def invoke(action, **fields):
            request.write_text(json.dumps({"action": action, "root": str(self.root), **fields}))
            result = subprocess.run([
                sys.executable, str(ROOT / "skills/learn/skills/skillify/scripts/skillify.py"),
                "invoke", str(ROOT / "skills/hill-climb"), "--",
                "native", "experiment", "--request", str(request)],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        invoke("init", **prepared)
        arm = invoke("allocate", arm="host")
        started = invoke("host-start", arm="host", run_key="host-work", expected=arm["identity"],
                         host="active-host", worker="worker", hypothesis="preserve valid fields")
        self.assertEqual(started["token_usage"], {"status": "unknown"})
        (Path(arm["worktree"]) / "product.txt").write_text("preserves fields")
        invoke("host-finish", run_key="host-work", outcome="frozen", message="host edit",
               writers_stopped=True)
        invoke("run", side="baseline", rep=0, run_key="old")
        invoke("run", side="candidate", arm="host", rep=0, run_key="new")
        result = invoke("compare", arm="host", baseline=["old"], candidate=["new"], decision="pick")
        self.assertEqual(result["decision"], "eligible")

    def test_evaluator_drift_stops_execution(self):
        self._init("drift")
        self.grader.write_text("print('changed')")
        request = self.directory / "bad.json"
        request.write_text(json.dumps({"action":"run", "root":str(self.root), "side":"baseline",
                                       "rep":0, "run_key":"attempt"}))
        result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(request)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed", result.stderr)
        self.assertEqual(self.call("status")["ledger"]["reserved_trials"], 0)


if __name__ == "__main__":
    unittest.main()
