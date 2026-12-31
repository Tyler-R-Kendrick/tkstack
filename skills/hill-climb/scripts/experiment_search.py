#!/usr/bin/env python3
"""Plan the next selection trials and summarize earlier attempts for the proposer.

Planning only decides what to measure. It stops spending on arms that cannot
win, and leaves every eligibility decision to the full frozen comparison.
"""
import hashlib
import json
import math
import statistics

from experiment_evaluate import _helper

RUNGS = (0.125, 0.25, 0.5, 1.0)


def rung_sizes(assignments):
    """Cumulative trial counts per arm. The first rung covers at least four pairs."""
    total = len(assignments)
    return sorted({min(total, max(4, math.ceil(total * share))) for share in RUNGS})


def standing(evaluation, baseline, rows, keys):
    """Paired gain and 95% half-width over shared assignments, or a gate failure."""
    gates = evaluation["required_gates"] + evaluation.get("candidate_only_gates", [])
    if any(row["gates"].get(gate) is not True for row in rows.values() for gate in gates):
        return {"pairs": len(rows), "failed": True}
    shared = [key for key in keys if key in rows and key in baseline]
    if not shared:
        return {"pairs": 0, "failed": False}
    measured = _helper.paired_metric({key: baseline[key] for key in shared}, rows,
                                     evaluation["metric"], evaluation["direction"])
    return {"pairs": len(shared), "failed": False, "gain": measured["gain"],
            "half_width": measured["paired_95_half_width"]}


def plan(evaluation, baseline, arms):
    """Return the next paired trials, dropped arms, and arms ready to compare.

    Rows map (case, rep) to a completed measurement. Successive halving compares
    arms on identical assignments. An arm is also dropped when its interval
    already excludes the minimum gain. Dropping never makes an arm eligible.
    """
    keys = [(case, rep) for rep in range(evaluation["repetitions"]) for case in evaluation["cases"]]
    sizes = rung_sizes(keys)
    alive, dropped = sorted(arms), {}
    for index, size in enumerate(sizes):
        block = keys[:size]
        waiting = [{"side": "baseline", "case": case, "rep": rep}
                   for case, rep in block if (case, rep) not in baseline]
        waiting += [{"side": "candidate", "arm": arm, "case": case, "rep": rep}
                    for arm in alive for case, rep in block if (case, rep) not in arms[arm]]
        scores = {}
        for arm in list(alive):
            score = standing(evaluation, baseline, arms[arm], block)
            if score["failed"]:
                dropped[arm] = {"reason": "required gate failed", "rung": index, **score}
                alive.remove(arm)
            scores[arm] = score
        waiting = [trial for trial in waiting if trial.get("arm") not in dropped]
        if waiting:
            return {"trials": waiting if alive else [], "alive": alive, "dropped": dropped, "ready": []}
        for arm in list(alive):
            score = scores[arm]
            if score["half_width"] is not None and score["gain"] + score["half_width"] < evaluation["min_gain"]:
                dropped[arm] = {"reason": "interval excludes the minimum gain", "rung": index, **score}
                alive.remove(arm)
        if size < len(keys):
            keep = max(1, math.ceil(len(alive) / 2))
            for arm in sorted(alive, key=lambda name: (-scores[name]["gain"], name))[keep:]:
                dropped[arm] = {"reason": "behind the leading half on the same trials", "rung": index, **scores[arm]}
                alive.remove(arm)
        if not alive:
            break
    # Fully measured arms, strongest first.
    ready = sorted(alive, key=lambda name: (-scores[name]["gain"], name))
    return {"trials": [], "alive": alive, "dropped": dropped, "ready": ready}


MAX_BATCH = 128


def _settled(root, core, config, config_id, generation):
    """Settled selection receipts for one frozen comparison, grouped by side and tree."""
    status = core.Ledger(root / "ledger.sqlite3").status(config["experiment"])
    states = {run["run_key"]: run["status"] for run in status["runs"]}
    groups, open_trials = {}, {}
    for path in sorted((root / "runs").glob("*.json")):
        record = core.read(path)
        if (record.get("split", "selection") != "selection" or record["config_digest"] != config_id
                or record["generation"] != generation):
            continue
        group = groups if states.get(path.stem) == "settled" else open_trials
        group.setdefault((record["side"], record["identity"]["tree"]), {})[
            (record["case"], record["rep"])] = path.stem
    return groups, open_trials, status


def _measured(root, core, config, git, keys, side, identity):
    """Verified rows, or None when any settled trial did not produce a measurement."""
    rows = core.rows_for(root, config, sorted(keys.values()), side, identity)
    if any(row["status"] != "completed" or not isinstance(row["gates"], dict)
           or not isinstance(row["metrics"], dict) for row in rows):
        return None
    return {(row["case"], row["rep"]): row for row in rows}


def next_trials(core, root, config, git, names):
    """Plan the next batch for frozen arms from verified ledger receipts."""
    if not isinstance(names, list) or not names or len(set(map(str, names))) != len(names):
        raise ValueError("next requires a nonempty unique list of frozen arms")
    config_id, generation = core.config_digest(root), git.generation(config["experiment"])
    groups, open_trials, status = _settled(root, core, config, config_id, generation)
    incumbent = core.baseline_identity(git, config)
    base_keys = groups.get(("baseline", incumbent["tree"]), {})
    baseline = _measured(root, core, config, git, base_keys, "baseline", incumbent)
    if baseline is None:
        raise ValueError("a baseline trial did not produce a measurement")
    arms, keys, blocked, trees = {}, {}, {}, {incumbent["tree"]: "the incumbent"}
    for arm in names:
        identity = core.approved_identity(root, config, git, arm)
        tree = identity["tree"]
        if tree in trees:
            blocked[arm] = {"reason": f"same tree as {trees[tree]}"}
            continue
        trees[tree] = arm
        keys[arm] = groups.get(("candidate", tree), {})
        rows = _measured(root, core, config, git, keys[arm], "candidate", identity)
        if rows is None or ("candidate", tree) in open_trials:
            blocked[arm] = {"reason": "a trial failed or needs reconciliation"}
            continue
        arms[arm] = rows
    if not arms:
        return {"trials": [], "alive": [], "dropped": blocked, "ready": [], "remaining_trials": None}
    result = plan(config["evaluation"], baseline, arms)
    result["dropped"].update(blocked)
    tree_of = {arm: tree for tree, arm in trees.items()}
    for trial in result["trials"]:
        tree = tree_of.get(trial.get("arm"), incumbent["tree"])
        text = json.dumps([config_id, generation, trial["side"], tree, trial["case"], trial["rep"]])
        trial["run_key"] = "n-" + hashlib.sha256(text.encode()).hexdigest()[:32]
    result["remaining_trials"] = status["max_trials"] - status["settled_trials"] - status["reserved_trials"]
    result["within_budget"] = len(result["trials"]) <= result["remaining_trials"]
    result["trials"] = result["trials"][:MAX_BATCH]
    result["ready"] = [{"arm": arm, "baseline": sorted(base_keys.values()),
                        "candidate": sorted(keys[arm].values())} for arm in result["ready"]]
    return result


def history(core, root, config, git, limit=20):
    """Summarize attempts for the next proposal. Holdout cases never appear here."""
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError("history limit must be between 1 and 200")
    metric, direction = config["evaluation"]["metric"], config["evaluation"]["direction"]
    sign = 1 if direction == "higher" else -1
    status = core.Ledger(root / "ledger.sqlite3").status(config["experiment"])
    settled = {run["run_key"] for run in status["runs"] if run["status"] == "settled"}
    order = {event["run_key"]: index for index, event in enumerate(status["events"])}
    hypotheses, names = {}, {}
    for item in status["host_proposals"]:
        outcome = item["outcome"] or {}
        if "identity" in outcome:
            hypotheses[outcome["identity"]["tree"]] = item["input"]["hypothesis"]
    for path in (root / "approvals").glob("*/*.json"):
        names[core.read(path)["identity"]["tree"]] = path.parent.name
    decisions = {}
    for path in (root / "decisions").glob("*.json"):
        saved = core.read(path)
        decisions[(saved["generation"], saved["spec"]["evaluator"], saved["spec"]["candidate"]["tree"])] = {
            "decision": saved["result"]["decision"], "reasons": saved["result"]["reasons"],
            "promoted": (root / "promotions" / (path.stem + ".completed.json")).is_file()}
    # Report only the holdout verdict. Its cases and scores must not guide edits.
    verdicts = {}
    for path in (*(root / "confirmations").glob("*.json"), *(root / "failed-confirmations").glob("*.json")):
        saved = core.read(path)
        saved = saved.get("confirmation", saved)
        verdicts[(saved["spec"]["evaluator"], saved["spec"]["candidate"]["tree"])] = saved["result"]["decision"]
    measured, latest = {}, {}
    for path in (root / "runs").glob("*.json"):
        record = core.read(path)
        if path.stem not in settled or record.get("split", "selection") != "selection":
            continue
        try:
            output = core.strict_json_loads(record["result"]["stdout"])
            value = output["metrics"][metric]
            failed = sorted(gate for gate, passed in output["gates"].items() if passed is not True)
        except (ValueError, KeyError, TypeError, AttributeError):
            value, failed = None, ["trial produced no measurement"]
        frame = (record["generation"], record["config_digest"], record["evaluator"])
        group = (frame, record["side"], record["identity"]["tree"])
        measured.setdefault(group, {})[(record["case"], record["rep"])] = (value, failed)
        latest[group] = max(latest.get(group, 0), order.get(path.stem, 0))
    current = (git.generation(config["experiment"]), core.config_digest(root))
    attempts, hard = [], []
    for (frame, side, tree), rows in sorted(measured.items(), key=lambda item: latest[item[0]]):
        base = next((values for (other, role, _), values in measured.items()
                     if other == frame and role == "baseline"), {})
        by_case = {}
        for key, (value, _) in rows.items():
            other = base.get(key, (None, None))[0] if side == "candidate" else 0
            if isinstance(value, (int, float)) and isinstance(other, (int, float)):
                by_case.setdefault(key[0], []).append(sign * (value - other))
        changes = sorted((statistics.mean(values), case) for case, values in by_case.items())
        if side == "baseline":
            if frame[:2] == current:
                hard = [{"case": case, metric: sign * value} for value, case in changes[:5]]
            continue
        entry = {"arm": names.get(tree), "hypothesis": hypotheses.get(tree), "trials": len(rows),
                 "same_contract": frame[1] == current[1],
                 "gain": statistics.mean(value for value, _ in changes) if changes else None,
                 "failed_gates": sorted({gate for _, failed in rows.values() for gate in failed}),
                 "worst_cases": [{"case": case, "change": value} for value, case in changes[:3]],
                 "best_cases": [{"case": case, "change": value} for value, case in changes[:-4:-1]],
                 "decision": "not compared", "reasons": [], "promoted": False,
                 "confirmation": verdicts.get((frame[2], tree), "not run")}
        entry.update(decisions.get((frame[0], frame[2], tree), {}))
        attempts.append(entry)
    return {"metric": metric, "direction": direction, "attempts": attempts[-limit:],
            "omitted_attempts": max(0, len(attempts) - limit), "weakest_incumbent_cases": hard,
            "limits": "Selection evidence for proposing only. Gains from stopped arms cover fewer trials."}
