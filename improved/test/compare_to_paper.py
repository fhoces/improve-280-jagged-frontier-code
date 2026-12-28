"""Compare a run on the authors' data with the printed numbers (match rule of log/frozen.txt).

python3 test/compare_to_paper.py <results.tsv> [--version WP2023|OS2026]

N = 385 is the first gate. A coefficient must lie within 4 percent of the printed one, with the same sign, and
round to the printed digits; its SE must round to the printed digits; the control mean too.
On made-up files this comparison must fail: made-up data never give a number of the study.
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def dec(x):
    s = str(x)
    return len(s.split(".")[1]) if "." in s else 0


def rounds_to(ours, printed):
    return round(ours, dec(printed)) == round(float(printed), dec(printed))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--version", default="WP2023")
    a = ap.parse_args()
    R = pd.read_csv(a.results, sep="\t")
    T = pd.read_csv(os.path.join(HERE, "targets.tsv"), sep="\t", dtype=str)
    T = T[T.version == a.version]
    ok_all = True
    for t in T.itertuples():
        tab = "Table1" if t.table == "Table4" else t.table
        r = R[(R.table == tab) & (R.column == int(t.column)) & (R.term == t.term)]
        if r.empty:
            print("MISSING\t%s col %s %s" % (t.table, t.column, t.term))
            ok_all = False
            continue
        r = r.iloc[0]
        c = float(t.coef)
        ok = (int(r.n) == int(t.n) and abs(r.coef - c) <= 0.04 * abs(c) and (r.coef > 0) == (c > 0)
              and rounds_to(r.coef, t.coef) and rounds_to(r.se, t.se) and rounds_to(r.control_mean, t.control_mean))
        ok_all &= ok
        print("%s\t%s col %s %s\tours %.3f (%.3f), N %d, control mean %.3f\tprinted %s (%s), N %s, control mean %s"
              % ("MATCH" if ok else "MISS", t.table, t.column, t.term, r.coef, r.se, r.n, r.control_mean,
                 t.coef, t.se, t.n, t.control_mean))
    print("ALL MATCH" if ok_all else "NOT A MATCH")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
