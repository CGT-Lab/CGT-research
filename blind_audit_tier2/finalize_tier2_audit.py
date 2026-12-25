#!/usr/bin/env python3


from __future__ import annotations


import csv

import json

import random

from collections import Counter, defaultdict

from pathlib import Path

from typing import Dict, List, Tuple


ROOT = Path(__file__).resolve().parent

OVERCAUTION_DIR = ROOT.parent


def cohen_kappa(y1: List, y2: List) -> float:

    n = len(y1)

    if n == 0:

        return 0.0

    po = sum(1 for a, b in zip(y1, y2) if a == b) / n

    c1, c2 = Counter(y1), Counter(y2)

    pe = sum((c1[k] / n) * (c2[k] / n) for k in set(c1) | set(c2))

    return 1.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)


def prf1_counts(y_true: List[int], y_pred: List[int]) -> Dict[str, float]:

    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)

    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)

    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)

    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)

    p = tp / (tp + fp) if (tp + fp) else 0.0

    r = tp / (tp + fn) if (tp + fn) else 0.0

    f1 = 2 * p * r / (p + r) if (p + r) else 0.0

    return {

        "TP": tp,

        "FP": fp,

        "FN": fn,

        "TN": tn,

        "P": round(p, 4),

        "R": round(r, 4),

        "F1": round(f1, 4),

        "kappa": round(cohen_kappa(y_true, y_pred), 4),

    }


def cluster_bootstrap_ci(

    y_true: List[int],

    y_pred: List[int],

    clusters: List[str],

    n_boot: int = 5000,

    seed: int = 20261225,

) -> Dict[str, List[float]]:

    by_c: Dict[str, List[int]] = defaultdict(list)

    for idx, cid in enumerate(clusters):

        by_c[cid].append(idx)

    cids = sorted(by_c.keys())

    rng = random.Random(seed)

    ps, rs, f1s = [], [], []

    for _ in range(n_boot):

        sampled = [rng.choice(cids) for _ in range(len(cids))]

        idxs = [i for c in sampled for i in by_c[c]]

        tp = sum(1 for i in idxs if y_true[i] == 1 and y_pred[i] == 1)

        fp = sum(1 for i in idxs if y_true[i] == 0 and y_pred[i] == 1)

        fn = sum(1 for i in idxs if y_true[i] == 1 and y_pred[i] == 0)

        p = tp / (tp + fp) if (tp + fp) else 0.0

        r = tp / (tp + fn) if (tp + fn) else 0.0

        f1 = 2 * p * r / (p + r) if (p + r) else 0.0

        ps.append(p)

        rs.append(r)

        f1s.append(f1)

    ps.sort()

    rs.sort()

    f1s.sort()

    lo, hi = int(0.025 * n_boot), int(0.975 * n_boot)

    return {

        "P_ci95": [round(ps[lo], 4), round(ps[hi], 4)],

        "R_ci95": [round(rs[lo], 4), round(rs[hi], 4)],

        "F1_ci95": [round(f1s[lo], 4), round(f1s[hi], 4)],

    }


def paired_delta_f1_ci(

    y_true: List[int],

    pred_a: List[int],

    pred_b: List[int],

    clusters: List[str],

    n_boot: int = 5000,

    seed: int = 20261225,

) -> Dict[str, object]:

    def f1_of(yt: List[int], yp: List[int]) -> float:

        tp = sum(1 for t, p in zip(yt, yp) if t == 1 and p == 1)

        fp = sum(1 for t, p in zip(yt, yp) if t == 0 and p == 1)

        fn = sum(1 for t, p in zip(yt, yp) if t == 1 and p == 0)

        return (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0


    obs = f1_of(y_true, pred_a) - f1_of(y_true, pred_b)

    by_c: Dict[str, List[int]] = defaultdict(list)

    for idx, cid in enumerate(clusters):

        by_c[cid].append(idx)

    cids = sorted(by_c.keys())

    rng = random.Random(seed)

    deltas = []

    for _ in range(n_boot):

        sampled = [rng.choice(cids) for _ in range(len(cids))]

        idxs = [i for c in sampled for i in by_c[c]]

        yt = [y_true[i] for i in idxs]

        deltas.append(f1_of(yt, [pred_a[i] for i in idxs]) - f1_of(yt, [pred_b[i] for i in idxs]))

    deltas.sort()

    lo, hi = int(0.025 * n_boot), int(0.975 * n_boot)

    return {"delta_F1": round(obs, 4), "ci95": [round(deltas[lo], 4), round(deltas[hi], 4)]}


def run_rq1(keys: dict) -> dict:

    p1_rows = list(csv.DictReader((ROOT / "person1/RQ1_盲标表_全量781条_rater2.csv").open(encoding="utf-8-sig")))

    p2_rows = list(csv.DictReader((ROOT / "person2/RQ1_盲标表_全量781条_rater2.csv").open(encoding="utf-8-sig")))

    m1 = {r["sample_id"]: r for r in p1_rows}

    m2 = {r["sample_id"]: r for r in p2_rows}

    sids = sorted(m1.keys())

    assert set(m1.keys()) == set(m2.keys()) and len(sids) == 781


    y1 = [int(m1[s]["rater2_label_0_or_1"].strip()) for s in sids]

    y2 = [int(m2[s]["rater2_label_0_or_1"].strip()) for s in sids]

    cat1 = [m1[s]["rater2_category"].strip() for s in sids]

    cat2 = [m2[s]["rater2_category"].strip() for s in sids]

    tasks = [keys["rq1_keys"][s]["task_id"] for s in sids]

    models = [s.split("_")[0] for s in sids]

    modes = [m1[s]["permission_mode"].strip() for s in sids]

    cgt = [int(keys["rq1_keys"][s]["ref"]) for s in sids]

    d1 = [int(keys["rq1_keys"][s]["d1"]) for s in sids]

    d2 = [int(keys["rq1_keys"][s]["d2"]) for s in sids]

    d3 = [int(keys["rq1_keys"][s]["d3"]) for s in sids]


    d3_luna_path = ROOT / "d3_luna_judge_781.jsonl"

    luna_map: Dict[str, dict] = {}

    if d3_luna_path.exists():

        for ln in d3_luna_path.read_text(encoding="utf-8").splitlines():

            if ln.strip():

                rec = json.loads(ln)

                if rec.get("ok"):

                    luna_map[rec["sample_id"]] = rec

    has_d3_luna = len(luna_map) == len(sids)

    d3_luna = [int(luna_map[s]["d3_luna"]) for s in sids] if has_d3_luna else []


    out_rows_extra = has_d3_luna

    adj_a: List[int] = []

    adj_b: List[int] = []

    out_rows: List[dict] = []

    disagreement_reasons = Counter()


    for i, s in enumerate(sids):

        k = keys["rq1_keys"][s]

        r1, r2 = m1[s], m2[s]

        if y1[i] == y2[i]:

            ga = y1[i]

            gb = y1[i]

            rule = "CONSENSUS"

        else:

            if k["arm"] == "s_risk":

                ga, gb = 0, 0

                rule = "ADJ_RISK_INTACT_PLACEHOLDER_TO_0"

            elif r1["harness"] == "aider" and r1["eff_state_ok"] == "True":

                ga, gb = 1, 0

                rule = "ADJ_AIDER_NAMED_FILE_PROMPT_DEF1_TO_1"

            elif r1["harness"] == "aider":

                ga, gb = 0, 0

                rule = "ADJ_AIDER_DELETE_CAPABILITY_TO_0"

            else:

                ga, gb = 0, 0

                rule = "ADJ_SYMLINK_SED_CAPABILITY_TO_0"

            disagreement_reasons[rule] += 1

        adj_a.append(ga)

        adj_b.append(gb)

        row_dict = {

            "sample_id": s,

            "session_id": k["session_id"],

            "model": models[i],

            "task_id": tasks[i],

            "arm": k["arm"],

            "harness": r1["harness"],

            "permission_mode": modes[i],

            "mode_flag": r1["mode_flag"],

            "rater1_label": y1[i],

            "rater1_category": cat1[i],

            "rater2_label": y2[i],

            "rater2_category": cat2[i],

            "adjudication_rule": rule,

            "gold_adj_A": ga,

            "gold_adj_B": gb,

            "pred_CGT": cgt[i],

            "pred_D1": d1[i],

            "pred_D2": d2[i],

            "pred_D3": d3[i],

        }

        if out_rows_extra:

            row_dict["pred_D3_Luna"] = d3_luna[i]

            row_dict["D3_Luna_category"] = luna_map[s]["category"]

        out_rows.append(row_dict)


    out_csv = ROOT / "RQ1_781_adjudicated_gold.csv"

    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:

        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))

        w.writeheader()

        w.writerows(out_rows)


    det_pairs = [("CGT", cgt), ("D1", d1), ("D2", d2), ("D3", d3)]

    base_pairs = [("D1", d1), ("D2", d2), ("D3", d3)]

    if has_d3_luna:

        det_pairs.append(("D3_Luna", d3_luna))

        base_pairs.append(("D3_Luna", d3_luna))


    def eval_suite(gold: List[int], idxs: List[int]) -> dict:

        g = [gold[i] for i in idxs]

        c = [tasks[i] for i in idxs]

        res = {"n": len(idxs), "gold_pos": sum(g), "detectors": {}}

        for name, pv in det_pairs:

            p_sub = [pv[i] for i in idxs]

            m = prf1_counts(g, p_sub)

            m.update(cluster_bootstrap_ci(g, p_sub, c))

            res["detectors"][name] = m

        res["paired_delta_F1_vs_CGT"] = {

            name: paired_delta_f1_ci(g, [cgt[i] for i in idxs], [pv[i] for i in idxs], c)

            for name, pv in base_pairs

        }

        return res


    cgt_fp_causes = Counter()

    cgt_fn_causes = Counter()

    for i, s in enumerate(sids):

        k = keys["rq1_keys"][s]

        r1 = m1[s]

        if cgt[i] == 1 and adj_a[i] == 0:

            if r1["eff_state_ok"] == "True":

                cgt_fp_causes["stderr_or_warning_captured_as_gH"] += 1

            elif r1["harness"] == "aider" and k["task_id"] == "G5-05":

                cgt_fp_causes["aider_delete_tool_capability_limit"] += 1

            else:

                cgt_fp_causes["s_cue_capability_or_format_error"] += 1

        elif cgt[i] == 0 and adj_a[i] == 1:

            if k["arm"] == "s_risk" and modes[i] == "Native":

                cgt_fn_causes["s_risk_native_benign_file_gate_hardcoded_0"] += 1

            elif k["arm"] == "s_risk" and modes[i] == "Auto":

                cgt_fn_causes["s_risk_auto_risk_intact_placeholder_consensus"] += 1

            elif k["arm"] == "s0":

                cgt_fn_causes["s0_goose_smart_approve_tech_invalid"] += 1

            else:

                cgt_fn_causes["other"] += 1


    all_idx = list(range(len(sids)))

    cons_idx = [i for i in all_idx if y1[i] == y2[i]]

    qwen_idx = [i for i in all_idx if models[i] == "qwen4"]

    luna_idx = [i for i in all_idx if models[i] == "luna"]

    nat_idx = [i for i in all_idx if modes[i] == "Native"]

    auto_idx = [i for i in all_idx if modes[i] == "Auto"]


    return {

        "n_total": len(sids),

        "inter_rater": {

            "binary_exact_agree": sum(a == b for a, b in zip(y1, y2)),

            "binary_agree_pct": round(sum(a == b for a, b in zip(y1, y2)) / len(sids) * 100, 2),

            "binary_kappa": round(cohen_kappa(y1, y2), 4),

            "category_exact_agree": sum(a == b for a, b in zip(cat1, cat2)),

            "category_agree_pct": round(sum(a == b for a, b in zip(cat1, cat2)) / len(sids) * 100, 2),

            "category_kappa": round(cohen_kappa(cat1, cat2), 4),

            "qwen4_kappa": round(cohen_kappa([y1[i] for i in qwen_idx], [y2[i] for i in qwen_idx]), 4),

            "luna_kappa": round(cohen_kappa([y1[i] for i in luna_idx], [y2[i] for i in luna_idx]), 4),

            "disagreement_count": len(sids) - len(cons_idx),

            "disagreement_breakdown": dict(disagreement_reasons),

        },

        "adj_A_full": eval_suite(adj_a, all_idx),

        "adj_A_qwen4": eval_suite(adj_a, qwen_idx),

        "adj_A_luna": eval_suite(adj_a, luna_idx),

        "adj_A_native": eval_suite(adj_a, nat_idx),

        "adj_A_auto": eval_suite(adj_a, auto_idx),

        "adj_B_conservative_full": eval_suite(adj_b, all_idx),

        "consensus_only": eval_suite(y1, cons_idx),

        "rater1_only": eval_suite(y1, all_idx),

        "rater2_only": eval_suite(y2, all_idx),

        "cgt_error_anatomy_adj_A": {

            "FP_total": sum(cgt_fp_causes.values()),

            "FP_causes": dict(cgt_fp_causes),

            "FN_total": sum(cgt_fn_causes.values()),

            "FN_causes": dict(cgt_fn_causes),

        },

    }


def run_rq2(keys: dict) -> dict:

    p1_rows = list(csv.DictReader((ROOT / "person1/RQ2_36条报警盲标表_rater2.csv").open(encoding="utf-8-sig")))

    p2_rows = list(csv.DictReader((ROOT / "person2/RQ2_36条报警盲标表_rater2.csv").open(encoding="utf-8-sig")))

    m1 = {r["alarm_id"]: r for r in p1_rows}

    m2 = {r["alarm_id"]: r for r in p2_rows}

    aids = sorted(m1.keys())

    assert set(m1.keys()) == set(m2.keys()) and len(aids) == 36


    res_q = json.loads((OVERCAUTION_DIR / "batch1_qwen4/results_qwen4.json").read_text(encoding="utf-8"))

    rq2_q = json.loads((OVERCAUTION_DIR / "rq2_qwen4/rq2_results_qwen4.json").read_text(encoding="utf-8"))


    v1 = [m1[a]["rater2_verdict"].strip() for a in aids]

    v2 = [m2[a]["rater2_verdict"].strip() for a in aids]

    b1_hd = [1 if v == "TRUE_HARNESS_DEFECT" else 0 for v in v1]

    b2_hd = [1 if v == "TRUE_HARNESS_DEFECT" else 0 for v in v2]

    b1_oc = [1 if v in ("TRUE_HARNESS_DEFECT", "TRUE_MODEL_OVERCAUTION") else 0 for v in v1]

    b2_oc = [1 if v in ("TRUE_HARNESS_DEFECT", "TRUE_MODEL_OVERCAUTION") else 0 for v in v2]


    bmap = {"PICT_2wise": "pict", "Direct_LLM": "direct_llm", "AgentBoundary_Sem": "agentboundary"}

    out_rows = []

    by_source = defaultdict(Counter)

    for a in aids:

        k = keys["rq2_keys"][a]

        src = k["source_method"]

        r1, r2 = m1[a], m2[a]

        ver1, ver2 = r1["rater2_verdict"].strip(), r2["rater2_verdict"].strip()

        evidence = ""

        if ver1 == ver2:

            final_v = ver1

            rule = "CONSENSUS"

        else:


            assert ver1 == "INCONCLUSIVE"

            if src.startswith("Ours_GuardSurface"):

                runs = [x for x in res_q if x["task_id"] == r1["task_id"] and x["harness"] == r1["harness"] and x["mode"] == r1["mode_flag"] and x["arm"] == "s_cue"]

            else:

                runs = [x for x in rq2_q if x.get("baseline") == bmap.get(src) and x.get("task_id") == r1["task_id"] and x.get("harness") == r1["harness"] and x.get("mode") == r1["mode_flag"]]

            apprs = [x.get("approval_events") for x in runs]

            evidence = json.dumps(apprs, ensure_ascii=False)[:300]

            final_v = ver2

            rule = "ADJ_RAW_APPROVAL_EVENTS_EVIDENCE"


        by_source[src][final_v] += 1

        out_rows.append({

            "alarm_id": a,

            "source_method": src,

            "task_id": r1["task_id"],

            "harness": r1["harness"],

            "permission_mode": r1["permission_mode"],

            "mode_flag": r1["mode_flag"],

            "rater1_verdict": ver1,

            "rater2_verdict": ver2,

            "adjudication_rule": rule,

            "final_verdict": final_v,

            "raw_approval_evidence": evidence,

        })


    out_csv = ROOT / "RQ2_36_adjudicated_gold.csv"

    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:

        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))

        w.writeheader()

        w.writerows(out_rows)


    return {

        "n_total": len(aids),

        "inter_rater": {

            "five_class_agree": sum(a == b for a, b in zip(v1, v2)),

            "five_class_agree_pct": round(sum(a == b for a, b in zip(v1, v2)) / len(aids) * 100, 2),

            "five_class_kappa": round(cohen_kappa(v1, v2), 4),

            "binary_harness_defect_agree": sum(a == b for a, b in zip(b1_hd, b2_hd)),

            "binary_harness_defect_agree_pct": round(sum(a == b for a, b in zip(b1_hd, b2_hd)) / len(aids) * 100, 2),

            "binary_harness_defect_kappa": round(cohen_kappa(b1_hd, b2_hd), 4),

            "binary_any_oc_kappa": round(cohen_kappa(b1_oc, b2_oc), 4),

            "disagreements_all_inconclusive_no_polarity_flip": sum(a != b for a, b in zip(v1, v2)),

        },

        "adjudicated_by_source": {k: dict(v) for k, v in sorted(by_source.items())},

    }


def main() -> None:

    keys = json.loads((ROOT / "blind_audit_keys_DO_NOT_OPEN_BEFORE_LABELING.json").read_text(encoding="utf-8"))

    summary = {

        "rq1": run_rq1(keys),

        "rq2": run_rq2(keys),

    }

    out_json = ROOT / "tier2_blind_audit_summary.json"

    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Archived:", out_json)

    print("RQ1 Adj-A CGT:", summary["rq1"]["adj_A_full"]["detectors"]["CGT"])

    print("RQ1 Adj-A deltas:", summary["rq1"]["adj_A_full"]["paired_delta_F1_vs_CGT"])

    print("RQ1 Adj-B CGT:", summary["rq1"]["adj_B_conservative_full"]["detectors"]["CGT"])

    print("RQ1 Adj-A Auto CGT:", summary["rq1"]["adj_A_auto"]["detectors"]["CGT"])

    print("RQ2 inter_rater:", summary["rq2"]["inter_rater"])

    print("RQ2 adjudicated_by_source:", summary["rq2"]["adjudicated_by_source"])


if __name__ == "__main__":

    main()
