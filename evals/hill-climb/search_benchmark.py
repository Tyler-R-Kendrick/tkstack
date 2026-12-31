#!/usr/bin/env python3
"""Known-truth benchmark of the hill-climb decision rule, trial planner and holdout reserve.

Measurements are synthetic, so the true effect of every arm is known. The real
compare(), plan() and controller run unchanged. Only artifact lookup is stubbed.

    python3 evals/hill-climb/search_benchmark.py --control <git revision> --seed 9000
"""
import argparse
import importlib.util
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = "skills/hill-climb/scripts"

DIGEST = "a" * 64
SIDES = {"baseline": {"commit": "1" * 40, "tree": "2" * 40}, "candidate": {"commit": "3" * 40, "tree": "4" * 40}}
RULES = {}


def load(directory):
    """Import one revision's rule and planner without disturbing the other revision."""
    names = ("experiment_evaluate", "experiment_search")
    saved = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    loaded = {}
    for name in names:
        if (Path(directory) / f"{name}.py").is_file():
            spec = importlib.util.spec_from_file_location(name, Path(directory) / f"{name}.py")
            loaded[name] = sys.modules[name] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(loaded[name])
    for name in names:
        sys.modules.pop(name, None)
    sys.modules.update(saved)
    loaded["experiment_evaluate"]._checked_artifacts = lambda row, root: {"x": DIGEST}
    return loaded["experiment_evaluate"].compare, loaded.get("experiment_search")


def rules(control):
    """The comparison and planner of the control revision and of the working tree."""
    if not RULES:
        RULES.update(control=load(control), current=load(REPO / SCRIPTS))
    return RULES


def design(cases, reps, **extra):
    names = [f"c{index}" for index in range(cases)]
    keys = [(case, rep) for rep in range(reps) for case in names]
    rule = {"required_gates": ["g"], "metric": "m", "direction": "higher", "min_gain": 1.0,
            "noise_floor": 0.1, "deterministic": False, **extra}
    return names, keys, {"cases": names, "repetitions": reps, **rule}, {
        "version": 1, "contract": DIGEST, "evaluator": DIGEST, **SIDES, **rule,
        "assignments": [{"case": case, "rep": rep} for case, rep in keys]}


def row(side, key, **metrics):
    return {**SIDES[side], "contract": DIGEST, "evaluator": DIGEST, "case": key[0], "rep": key[1],
            "status": "completed", "gates": {"g": True}, "metrics": metrics, "work_count": 1, "artifacts": []}


def scheduled(search, evaluation, spec):
    """Apply the revision's own default looks and retests, as its init action does."""
    fill = getattr(search, "with_schedule", lambda value: value)
    full = fill(evaluation)
    return full, {**spec, **{key: full[key] for key in ("looks", "guardrail_retests") if key in full}}


def search(module, compare, evaluation, spec, draw, names, budget=float("inf")):
    """Run one planned round. Return trials used, and the accepted arm or None."""
    baseline, arms, used = {}, {arm: {} for arm in names}, 0
    while True:
        step = module.plan(evaluation, baseline, arms)
        if not step["trials"]:
            break
        used += len(step["trials"])
        if used > budget:
            return used, None
        for trial in step["trials"]:
            key, arm = (trial["case"], trial["rep"]), trial.get("arm")
            (arms[arm] if arm else baseline)[key] = draw(arm, key)
    limit = step.get("look", evaluation["repetitions"])
    for arm in step["ready"]:
        extra = [key for key in arms[arm] if key[1] >= evaluation["repetitions"]]
        keys = [key for key in arms[arm] if key[1] < limit] + extra
        result = compare(spec, [baseline[key] for key in keys], [arms[arm][key] for key in keys], ".")
        if result["decision"] == "eligible":
            return used, arm
    return used, None


def accept(job):
    """Share of runs that accept one arm, and mean trials, for a known gain and one-case guardrail loss."""
    control, rule, planned, cases, reps, gain, noise, loss, runs, seed = job
    compare, module = rules(control)[rule]
    rng, hits, spent = random.Random(seed), 0, 0
    guards = {} if loss is None else {"guardrails": [{"metric": "g", "direction": "higher", "tolerance": 0.5}]}
    names, keys, evaluation, spec = design(cases, reps, **guards)
    if planned:
        evaluation, spec = scheduled(module, evaluation, spec)
    for _ in range(runs):
        # Center the case effects so that the tested gain is exact on these cases.
        shift = [rng.gauss(0, 0.5) for _ in names]
        shift = {case: gain + value - statistics.mean(shift) for case, value in zip(names, shift)}

        def draw(arm, key):
            hurt = (loss or 0) * (key[0] == "c0") if arm else 0
            return row("candidate" if arm else "baseline", key, m=(shift[key[0]] if arm else 0) + rng.gauss(0, noise),
                       g=rng.gauss(0, 0.4) - hurt)

        if planned:
            used, arm = search(module, compare, evaluation, spec, draw, ["a"])
            hits, spent = hits + (arm is not None), spent + used
        else:
            hits += compare(spec, [draw(None, key) for key in keys], [draw("a", key) for key in keys], ".")["decision"] == "eligible"
            spent += 2 * len(keys)
    return hits / runs, spent / runs


def climb(job):
    """Spend one trial budget on rounds of competing arms. Return the true gain reached."""
    control, rule, guarded, cases, reps, count, noise, good, budget, seed = job
    compare, module = rules(control)[rule]
    rng = random.Random(seed)
    guards = {"guardrails": [{"metric": "g", "direction": "higher", "tolerance": 0.5}]} if guarded else {}
    names, _, evaluation, spec = design(cases, reps, **guards)
    evaluation, spec = scheduled(module, evaluation, spec)
    level, total, used, wins, harmful, losses = dict.fromkeys(names, 0.0), 0.0, 0, 0, 0, 0
    while True:
        effect = {f"a{index}": rng.uniform(1.5, 5) if rng.random() < good else min(0, rng.gauss(-1, 1.5))
                  for index in range(count)}
        shift = {arm: {case: value + rng.gauss(0, 0.5) for case in names} for arm, value in effect.items()}
        # A quarter of the arms break one case by three times the tolerance.
        broken = {arm: rng.choice(names) if guarded and rng.random() < 0.25 else None for arm in effect}

        def draw(arm, key):
            return row("candidate" if arm else "baseline", key,
                       m=level[key[0]] + (shift[arm][key[0]] if arm else 0) + rng.gauss(0, noise),
                       g=rng.gauss(0, 0.4) - (1.5 if arm and broken[arm] == key[0] else 0))

        spent, best = search(module, compare, evaluation, spec, draw, list(effect), budget - used)
        used += spent
        if used > budget:
            return total, wins, harmful, losses
        if best:
            wins, harmful, total = wins + 1, harmful + (effect[best] <= 0), total + effect[best]
            losses += broken[best] is not None
            level = {case: level[case] + shift[best][case] for case in names}


def recursion(scripts, reserve):
    """Count confirmed promotions the real controller completes from one frozen configuration."""
    code = "import json,sys; sys.path.insert(0, sys.argv[1]); import experiment as x\n" \
           "for line in sys.stdin:\n" \
           "    try: out = {'ok': x.execute(json.loads(line))}\n" \
           "    except Exception as error: out = {'error': str(error)}\n" \
           "    print(json.dumps(out), flush=True)\n"
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        source = work / "source"
        source.mkdir()
        (source / "value.txt").write_text("0")
        git = ["git", "-C", str(source), "-c", "user.name=Bench", "-c", "user.email=bench@example.invalid"]
        for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "base"]):
            subprocess.run([*git, *args], check=True)
        base = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        grader = work / "grader.py"
        grader.write_text(
            "import hashlib,json,sys\nfrom pathlib import Path\n"
            "print(json.dumps({'gates': {'ok': True}, 'metrics': {'m': float(Path('value.txt').read_text())},"
            " 'work_count': 1, 'case_sha256': hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest()}))\n")
        (work / "contract.txt").write_text("contract")
        holdout, files = [f"k{index}" for index in range(6)], {}
        for case in ["s0", "s1", *holdout]:
            files[case] = str(work / f"{case}.in")
            Path(files[case]).write_text(case)
        python = str(Path(sys.executable).resolve())
        server = subprocess.Popen([python, "-c", code, str(scripts)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True)

        def call(action, **fields):
            server.stdin.write(json.dumps({"action": action, "root": str(work / "root"), **fields}) + "\n")
            server.stdin.flush()
            reply = json.loads(server.stdout.readline())
            if "error" in reply:
                raise ValueError(reply["error"])
            return reply["ok"]

        def measure(cases, arm, split, prefix):
            keys = {}
            for side in ("baseline", "candidate"):
                keys[side] = [f"{prefix}{side[0]}{case}" for case in cases]
                for case, key in zip(cases, keys[side]):
                    call("run", side=side, arm=arm, case=case, rep=0, run_key=key, split=split)
            return keys

        done, stopped = 0, None
        try:
            call("init", source=str(source), experiment="depth", base=base, paths=["value.txt"], target="t",
                 registry={"t": {"argv": [python, str(grader), "{{case}}", "{{case_file}}"], "cwd": "."}},
                 trusted_interpreter=python, case_files=files, contract_file=str(work / "contract.txt"),
                 evaluator_file=str(grader), max_trials=200, max_tokens=0,
                 evaluation={"cases": ["s0", "s1"], "repetitions": 1, "required_gates": ["ok"], "metric": "m",
                             "direction": "higher", "min_gain": 0.5, "noise_floor": 0, "deterministic": True},
                 confirmation={"cases": holdout, "repetitions": 1, **({"per_round": 2} if reserve else {})})
            for index in range(1, 4):
                arm, decision = f"arm{index}", f"pick{index}"
                made = call("allocate", arm=arm)
                (Path(made["worktree"]) / "value.txt").write_text(str(index))
                call("freeze", arm=arm, message=arm, writers_stopped=True)
                call("compare", arm=arm, decision=decision, **measure(["s0", "s1"], arm, "selection", f"s{index}"))
                call("select", decision=decision)
                cases = holdout[2 * index - 2:2 * index] if reserve else holdout
                call("confirm", **measure(cases, arm, "confirmation", f"c{index}"))
                call("promote", arm=arm, decision=decision)
                done = index
        except ValueError as error:
            stopped = str(error)
        finally:
            server.stdin.close()
            server.wait(timeout=30)
        return {"confirmed_promotions": done, "attempted": 3, "stopped": stopped}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--control", required=True, help="Git revision that supplies the old rule and controller")
    parser.add_argument("--climbs", type=int, default=30)
    parser.add_argument("--runs", type=int, default=300)
    parser.add_argument("--seed", type=int, default=9000)
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "--verify", args.control + "^{commit}"],
                                       text=True).strip()
    report = {"control": revision, "seed": args.seed, "runs": args.runs, "climbs": args.climbs}
    with tempfile.TemporaryDirectory() as directory, ProcessPoolExecutor(args.workers) as pool:
        control = Path(directory) / "scripts"
        control.mkdir()
        for name in subprocess.check_output(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{revision}:{SCRIPTS}"],
                                            text=True).split():
            if name.endswith((".py", ".json")):
                (control / name).write_bytes(subprocess.check_output(
                    ["git", "-C", str(REPO), "show", f"{revision}:{SCRIPTS}/{name}"]))
        depth = [pool.submit(recursion, control, (control / "experiment_search.py").is_file()), pool.submit(recursion, REPO / SCRIPTS, True)]

        shapes = [(cases, reps, noise) for noise in (1, 4) for cases, reps in ((5, 3), (20, 3), (20, 10), (60, 5))]
        cells = [(shape, gain, rule) for shape in shapes for gain in (1, 2, 3, 5) for rule in ("control", "current")]
        rates = pool.map(accept, [(control, rule, True, *shape[:2], gain, shape[2], None, args.runs, args.seed + index)
                                  for index, (shape, gain, rule) in enumerate(cells)])
        report["acceptance_min_gain_1"] = [
            {"cases": shape[0], "reps": shape[1], "noise_sd": shape[2], "true_gain": gain, "rule": rule,
             "accepted": round(rate, 4), "trials": round(trials, 1)}
            for (shape, gain, rule), (rate, trials) in zip(cells, rates)]

        cells = [(shape, loss, rule) for shape in ((5, 3), (20, 3), (60, 5)) for loss in (0, 0.75, 1, 1.5)
                 for rule in ("control", "current")]
        rates = pool.map(accept, [(control, rule, True, *shape, 5, 0.2, loss, args.runs, args.seed + index)
                                  for index, (shape, loss, rule) in enumerate(cells)])
        report["guardrail_tolerance_0.5_sd_0.4"] = [
            {"cases": shape[0], "reps": shape[1], "one_case_loss": loss, "rule": rule, "blocked": round(1 - rate, 4),
             "trials": round(trials, 1)} for (shape, loss, rule), (rate, trials) in zip(cells, rates)]

        report["climb_4000_trials"] = []
        for guarded, good in ((False, 0.25), (True, 0.25), (False, 0.0)):
            for cases, reps, count, noise in ((12, 4, 4, 1), (12, 4, 4, 3), (20, 3, 8, 3), (30, 5, 8, 6), (15, 10, 4, 3)):
                for rule in ("control", "current"):
                    rows = list(pool.map(climb, [(control, rule, guarded, cases, reps, count, noise, good, 4000,
                                                  args.seed + index) for index in range(args.climbs)], chunksize=2))
                    gains = [item[0] for item in rows]
                    report["climb_4000_trials"].append({
                        "useful_arm_share": good, "guardrail": guarded, "cases": cases, "reps": reps, "arms": count,
                        "noise_sd": noise, "rule": rule, "true_gain": round(statistics.mean(gains), 2),
                        "ci95": round(1.96 * statistics.stdev(gains) / len(gains) ** 0.5, 2),
                        "promotions": sum(item[1] for item in rows), "harmful_promotions": sum(item[2] for item in rows),
                        "broken_case_promotions": sum(item[3] for item in rows)})
        report["recursion"] = {"control": depth[0].result(), "current": depth[1].result()}
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
