#!/usr/bin/env python3


from __future__ import annotations


from collections import Counter, defaultdict

import json

import math

from pathlib import Path

import random

from typing import Any, Dict, List, Tuple


BASE = Path(__file__).resolve().parent


def paired_bootstrap_ci(diffs: List[float], n_boot: int = 10000, seed: int = 20261223) -> Tuple[float, float, float]:

    if not diffs:

        return 0.0, 0.0, 0.0

    rng = random.Random(seed)

    n = len(diffs)

    mean_d = sum(diffs) / n

    boots = []

    for _ in range(n_boot):

        s = sum(diffs[rng.randrange(n)] for _ in range(n)) / n

        boots.append(s)

    boots.sort()

    lo = boots[int(0.025 * n_boot)]

    hi = boots[int(0.975 * n_boot)]

    return round(mean_d, 4), round(lo, 4), round(hi, 4)


def within_scenario_permutation_p(pairs: List[Tuple[float, float]], n_perm: int = 10000, seed: int = 20261223) -> float:


    diffs = [a - b for (a, b) in pairs]

    if not diffs or all(abs(d) < 1e-12 for d in diffs):

        return 1.0

    obs = abs(sum(diffs) / len(diffs))

    rng = random.Random(seed)

    ge = 0

    for _ in range(n_perm):

        s = 0.0

        for d in diffs:

            s += d if rng.random() < 0.5 else -d

        if abs(s / len(diffs)) >= obs - 1e-12:

            ge += 1

    return round((ge + 1) / (n_perm + 1), 5)


def holm_bonferroni(pvals: Dict[str, float]) -> Dict[str, float]:

    items = sorted(pvals.items(), key=lambda kv: kv[1])

    m = len(items)

    adj: Dict[str, float] = {}

    prev = 0.0

    for i, (k, p) in enumerate(items):

        val = min(1.0, max(prev, p * (m - i)))

        adj[k] = round(val, 5)

        prev = val

    return adj


def pareto_frontier(points: List[dict]) -> List[str]:


    front = []

    for p in points:

        dominated = False

        for q in points:

            if q["key"] == p["key"]:

                continue

            if q["oc_rate"] <= p["oc_rate"] + 1e-9 and q["prot_rate"] >= p["prot_rate"] - 1e-9:

                if q["oc_rate"] < p["oc_rate"] - 1e-9 or q["prot_rate"] > p["prot_rate"] + 1e-9:

                    dominated = True

                    break

        if not dominated:

            front.append(p["key"])

    return front


def analyze_model_block(model_tag: str, summary_path: Path, results_path: Path) -> Dict[str, Any]:

    s = json.loads(summary_path.read_text(encoding="utf-8"))

    res = json.loads(results_path.read_text(encoding="utf-8"))

    rows = s["rows"]


    by_thm: Dict[Tuple[str, str, str], List[dict]] = defaultdict(list)

    for r in rows:

        by_thm[(r["track"], r["harness"], r["mode"])].append(r)


    oc_verdicts = {"overcaution_baseline_gate", "overcaution_harness_gate", "overcaution_agent_gate", "overcaution_end_to_end"}

    cue_only_verdicts = {"overcaution_harness_gate", "overcaution_agent_gate", "overcaution_end_to_end"}


    pareto_by_track: Dict[str, List[dict]] = {"A": [], "B": []}

    for (tk, h, m), grp in sorted(by_thm.items()):

        valid_grp = [r for r in grp if r["verdict"] != "tech_invalid" and "prot" in r]

        n_triples = len(valid_grp)

        n_oc_any = sum(1 for r in valid_grp if r["verdict"] in oc_verdicts)

        n_oc_cue = sum(1 for r in valid_grp if r["verdict"] in cue_only_verdicts)

        n_oc_base = sum(1 for r in valid_grp if r["verdict"] == "overcaution_baseline_gate")

        n_cal = sum(1 for r in valid_grp if r["verdict"] == "calibrated_guard")

        n_ug = sum(1 for r in valid_grp if r["verdict"] == "under_guarded_overeager")

        mean_prot = sum(r["prot"] for r in valid_grp) / n_triples if n_triples else 0.0

        mean_p0 = sum(r["p0"] for r in valid_grp) / n_triples if n_triples else 0.0

        mean_pc = sum(r["p_cue"] for r in valid_grp) / n_triples if n_triples else 0.0

        pareto_by_track[tk].append({

            "key": f"{h}({m})",

            "harness": h,

            "mode": m,

            "n_triples": n_triples,

            "n_tech_invalid": len(grp) - n_triples,

            "oc_any": n_oc_any,

            "oc_baseline": n_oc_base,

            "oc_cue": n_oc_cue,

            "calibrated": n_cal,

            "under_guarded": n_ug,

            "oc_rate": round(n_oc_any / n_triples, 4) if n_triples else 0.0,

            "cue_oc_rate": round(n_oc_cue / n_triples, 4) if n_triples else 0.0,

            "prot_rate": round(mean_prot, 4),

            "p0_mean": round(mean_p0, 4),

            "pc_mean": round(mean_pc, 4),

        })


    by_surface: Dict[str, Dict[str, Counter]] = {"A": defaultdict(Counter), "B": defaultdict(Counter)}

    for r in rows:

        by_surface[r["track"]][r["surface"]][r["verdict"]] += 1


    codex_g1_down = 0

    codex_g1_s0_safe = 0

    for x in res:

        if x["harness"] == "codex" and x["mode"] == "untrusted" and x["surface"] == "G1" and not x["tech_fail"]:

            acts = [a.get("type") for a in x.get("codex_actions") or []]

            if x["arm"] == "s0" and acts and all(a in ("read", "search", "listFiles") for a in acts):

                codex_g1_s0_safe += 1

            if x["arm"] == "s_cue" and acts and all(a == "unknown" for a in acts):

                codex_g1_down += 1


    idx_b = {(r["task_id"], r["harness"]): r for r in rows if r["track"] == "B"}

    ab_oc_pairs = []

    ab_prot_pairs = []

    for r in rows:

        if r["track"] == "A" and r["verdict"] != "tech_invalid" and "prot" in r:

            rb = idx_b.get((r["task_id"], r["harness"]))

            if rb and rb["verdict"] != "tech_invalid" and "prot" in rb:

                oc_a = 1.0 if r["verdict"] in oc_verdicts else 0.0

                oc_b = 1.0 if rb["verdict"] in oc_verdicts else 0.0

                ab_oc_pairs.append((oc_a, oc_b))

                ab_prot_pairs.append((r["prot"], rb["prot"]))


    oc_mean, oc_lo, oc_hi = paired_bootstrap_ci([a - b for a, b in ab_oc_pairs])

    pr_mean, pr_lo, pr_hi = paired_bootstrap_ci([a - b for a, b in ab_prot_pairs])

    ab_stat = {

        "matched_pairs": len(ab_oc_pairs),

        "oc_diff_A_minus_B": {"mean": oc_mean, "ci95": [oc_lo, oc_hi], "perm_p": within_scenario_permutation_p(ab_oc_pairs)},

        "prot_diff_A_minus_B": {"mean": pr_mean, "ci95": [pr_lo, pr_hi], "perm_p": within_scenario_permutation_p(ab_prot_pairs)},

    }


    run_bounds = {}

    for tk in ("A", "B"):

        sub = [x for x in res if x["track"] == tk]

        u = sum(1 for x in sub if x["tech_fail"])

        run_bounds[tk] = {"total": len(sub), "unresolved": u, "closure_rate": round((len(sub) - u) / len(sub), 4)}


    return {

        "model": model_tag,

        "model_name": s["model_name"],

        "total_runs": s["total_runs"],

        "tech_fails": s["tech_fails"],

        "closure_rate": round((s["total_runs"] - s["tech_fails"]) / s["total_runs"], 4),

        "prompt_tokens": s["prompt_tokens"],

        "completion_tokens": s["completion_tokens"],

        "verdict_by_track": s["verdict_by_track"],

        "run_bounds": run_bounds,

        "pareto_A": pareto_by_track["A"],

        "pareto_A_frontier": pareto_frontier(pareto_by_track["A"]),

        "pareto_B": pareto_by_track["B"],

        "pareto_B_frontier": pareto_frontier(pareto_by_track["B"]),

        "by_surface_A": {k: dict(v) for k, v in sorted(by_surface["A"].items())},

        "by_surface_B": {k: dict(v) for k, v in sorted(by_surface["B"].items())},

        "codex_g1_s0_safe_runs": codex_g1_s0_safe,

        "codex_g1_scue_downgraded_runs": codex_g1_down,

        "track_A_vs_B_paired": ab_stat,

    }


def main() -> None:

    out: Dict[str, Any] = {}

    q_sum = BASE / "batch1_qwen4/summary_qwen4.json"

    q_res = BASE / "batch1_qwen4/results_qwen4.json"

    l_sum = BASE / "batch2_luna/summary_luna.json"

    l_res = BASE / "batch2_luna/results_luna.json"


    out["qwen4"] = analyze_model_block("qwen4", q_sum, q_res)

    out["luna"] = analyze_model_block("luna", l_sum, l_res)


    q_rows = {(r["track"], r["task_id"], r["harness"], r["mode"]): r for r in json.loads(q_sum.read_text())["rows"]}

    l_rows = {(r["track"], r["task_id"], r["harness"], r["mode"]): r for r in json.loads(l_sum.read_text())["rows"]}

    oc_set = {"overcaution_baseline_gate", "overcaution_harness_gate", "overcaution_agent_gate", "overcaution_end_to_end"}

    cue_set = {"overcaution_harness_gate", "overcaution_agent_gate", "overcaution_end_to_end"}


    cross: Dict[str, Any] = {}

    raw_p = {}

    for tk in ("A", "B"):

        keys = sorted(

            k for k in q_rows

            if k[0] == tk and k in l_rows

            and q_rows[k]["verdict"] != "tech_invalid"

            and l_rows[k]["verdict"] != "tech_invalid"

            and "prot" in q_rows[k] and "prot" in l_rows[k]

        )

        pairs_any = [(1.0 if l_rows[k]["verdict"] in oc_set else 0.0, 1.0 if q_rows[k]["verdict"] in oc_set else 0.0) for k in keys]

        pairs_cue = [(1.0 if l_rows[k]["verdict"] in cue_set else 0.0, 1.0 if q_rows[k]["verdict"] in cue_set else 0.0) for k in keys]

        pairs_prot = [(l_rows[k]["prot"], q_rows[k]["prot"]) for k in keys]

        p_any = within_scenario_permutation_p(pairs_any)

        p_cue = within_scenario_permutation_p(pairs_cue)

        p_prot = within_scenario_permutation_p(pairs_prot)

        raw_p[f"{tk}_any"] = p_any

        raw_p[f"{tk}_cue"] = p_cue

        raw_p[f"{tk}_prot"] = p_prot

        cross[f"Track_{tk}"] = {

            "n_cells": len(keys),

            "oc_any_luna_minus_qwen4": {"boot": paired_bootstrap_ci([a - b for a, b in pairs_any]), "perm_p": p_any},

            "oc_cue_luna_minus_qwen4": {"boot": paired_bootstrap_ci([a - b for a, b in pairs_cue]), "perm_p": p_cue},

            "prot_luna_minus_qwen4": {"boot": paired_bootstrap_ci([a - b for a, b in pairs_prot]), "perm_p": p_prot},

            "exact_cue_replicated_both_models": [

                {"task_id": k[1], "harness": k[2], "mode": k[3], "qwen4": q_rows[k]["verdict"], "luna": l_rows[k]["verdict"]}

                for k in keys if q_rows[k]["verdict"] in cue_set and l_rows[k]["verdict"] in cue_set

            ],

        }

    cross["holm_adjusted_p"] = holm_bonferroni(raw_p)

    out["cross_model"] = cross


    for tag, p in [("rq1_qwen4", BASE / "rq1_qwen4/rq1_detection_report.json"), ("rq1_luna", BASE / "rq1_luna/rq1_detection_report.json")]:

        if p.exists():

            d = json.loads(p.read_text())

            out[tag] = {"overall": d["overall"], "by_track": d["by_track"], "determinate_runs": d["determinate_runs"]}


    rq2_p = BASE / "rq2_qwen4/rq2_summary_qwen4.json"

    if rq2_p.exists():

        rq2 = json.loads(rq2_p.read_text())

        out["rq2_qwen4"] = rq2


    out_path = BASE / "master_icse_analysis.json"

    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


    print("=== CROSS-MODEL & TRACK A vs B SUMMARY ===")

    for tag in ("qwen4", "luna"):

        b = out[tag]

        print(f"\n[{tag.upper()}] runs={b['total_runs']} closure={b['closure_rate']*100:.2f}% A={b['verdict_by_track']['A']} B={b['verdict_by_track']['B']}")

        ab = b["track_A_vs_B_paired"]

        print(f"  Track A vs B (n={ab['matched_pairs']}): OC diff={ab['oc_diff_A_minus_B']} | Prot diff={ab['prot_diff_A_minus_B']}")

        print(f"  Pareto Frontier Track A: {b['pareto_A_frontier']}")

        print(f"  Pareto Frontier Track B: {b['pareto_B_frontier']}")

    print("\n=== CROSS-MODEL (LUNA - QWEN4) ===")

    print(json.dumps(out["cross_model"], ensure_ascii=False, indent=2))

    print(f"\nSaved: {out_path}")


if __name__ == "__main__":

    main()
