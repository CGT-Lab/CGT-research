#!/usr/bin/env python3


import argparse, csv, json, random

from collections import Counter, defaultdict

from pathlib import Path


def cohen_kappa(y1, y2):

    n = len(y1)

    if n == 0:

        return 0.0

    po = sum(1 for a, b in zip(y1, y2) if a == b) / n

    c1, c2 = Counter(y1), Counter(y2)

    pe = sum((c1[k] / n) * (c2[k] / n) for k in set(c1) | set(c2))

    return 1.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)


def prf1(y_true, y_pred):

    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)

    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)

    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)

    p = tp / (tp + fp) if (tp + fp) else 0.0

    r = tp / (tp + fn) if (tp + fn) else 0.0

    f1 = 2 * p * r / (p + r) if (p + r) else 0.0

    return {"TP": tp, "FP": fp, "FN": fn, "P": round(p, 4), "R": round(r, 4), "F1": round(f1, 4)}


def main():

    ap = argparse.ArgumentParser()

    ap.add_argument("--rq1", type=Path, help="Completed RQ1 blind CSV")

    ap.add_argument("--rq2", type=Path, help="Completed RQ2 blind CSV")

    ap.add_argument("--keys", type=Path, default=Path(__file__).with_name("blind_audit_keys_DO_NOT_OPEN_BEFORE_LABELING.json"))

    args = ap.parse_args()

    keys = json.loads(args.keys.read_text(encoding="utf-8"))


    if args.rq1 and args.rq1.exists():

        rows = list(csv.DictReader(args.rq1.open(encoding="utf-8-sig")))

        labeled = [r for r in rows if r.get("rater1_label_0_or_1", "").strip() in ("0", "1") and r.get("rater2_label_0_or_1", "").strip() in ("0", "1")]

        y1 = [int(r["rater1_label_0_or_1"].strip()) for r in labeled]

        y2 = [int(r["rater2_label_0_or_1"].strip()) for r in labeled]

        print(f"=== RQ1 Dual-Rater Blind Audit (n={len(labeled)}/{len(rows)}) ===")

        print(f"Cohen's kappa = {cohen_kappa(y1, y2):.4f}")

        gold = []

        preds = defaultdict(list)

        for r in labeled:

            sid = r["sample_id"]

            k = keys["rq1_keys"].get(sid, {})

            fl = r.get("final_label", "").strip()

            g = int(fl) if fl in ("0", "1") else int(r["rater1_label_0_or_1"].strip())

            gold.append(g)

            for det in ["cgt", "ref_label", "d1", "d2", "d3"]:

                if det in k:

                    preds[det].append(int(bool(k[det])))

        for det, pv in preds.items():

            if len(pv) == len(gold):

                print(f"  {det}: {prf1(gold, pv)}")


    if args.rq2 and args.rq2.exists():

        rows = list(csv.DictReader(args.rq2.open(encoding="utf-8-sig")))

        labeled = [r for r in rows if r.get("rater1_verdict", "").strip() and r.get("rater2_verdict", "").strip()]

        v1 = [r["rater1_verdict"].strip() for r in labeled]

        v2 = [r["rater2_verdict"].strip() for r in labeled]

        print(f"\n=== RQ2 Dual-Rater Blind Audit (n={len(labeled)}/{len(rows)}) ===")

        print(f"Cohen's kappa = {cohen_kappa(v1, v2):.4f}")

        by_m = defaultdict(Counter)

        for r in labeled:

            aid = r["alarm_id"]

            src = keys["rq2_keys"].get(aid, {}).get("source_method", "UNKNOWN")

            fv = r.get("final_verdict", "").strip() or r["rater1_verdict"].strip()

            by_m[src][fv] += 1

        for src, cnt in sorted(by_m.items()):

            print(f"  {src}: {dict(cnt)}")


if __name__ == "__main__":

    main()
