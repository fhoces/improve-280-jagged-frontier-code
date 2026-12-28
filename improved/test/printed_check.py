"""A check of the regression step on values the paper prints (test/ only; printed targets never enter code/).

python3 test/printed_check.py [--out out/printed_check.txt]

With the two treatment dummies alone, a coefficient is the difference of arm means, its robust variance is a sum
over the two arms of the squared deviations (HC0 to HC3 differ only by small factors), and R2 is the between-arm
share of the total sum of squares. The published version's Table 2 prints N, mean and SD by arm. Every printed
mean and SD is taken as an interval (plus or minus half its last digit), and the check passes when the printed
coefficient, SE and R2 of column 1 fall inside the interval these give (widened by half the last printed digit).
Completion and timing are the same in both versions (WP Tables 2 and 3, published Tables 5 and 6). Quality of
Table 2 belongs to the published three-grader version, so it is checked against the published Table 4.
"""
import argparse
import itertools
import os

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
PAIRS = {"quality_OS2026": ("OS2026", "Table4"), "completion": ("WP2023", "Table2"), "timing": ("WP2023", "Table3")}


def se_variants(sa, na, sc, nc, n=385, k=3):
    hc0 = (na - 1) * sa ** 2 / na ** 2 + (nc - 1) * sc ** 2 / nc ** 2
    return {"HC0": np.sqrt(hc0), "HC1": np.sqrt(hc0 * n / (n - k)), "HC2": np.sqrt(sa ** 2 / na + sc ** 2 / nc),
            "HC3": np.sqrt(sa ** 2 / (na - 1) + sc ** 2 / (nc - 1))}


def r2(ns, ms, ss):
    N = sum(ns)
    g = sum(n * m for n, m in zip(ns, ms)) / N
    between = sum(n * (m - g) ** 2 for n, m in zip(ns, ms))
    within = sum((n - 1) * s ** 2 for n, s in zip(ns, ss))
    return between / (between + within)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "out", "printed_check.txt"))
    a = ap.parse_args()
    S = pd.read_csv(os.path.join(HERE, "summary_printed.tsv"), sep="\t")
    T = pd.read_csv(os.path.join(HERE, "targets.tsv"), sep="\t")
    lines, ok_all = [], True
    for outcome, (ver, tab) in PAIRS.items():
        d = S[S.outcome == outcome].set_index("arm")
        hm = 0.5 * 10.0 ** (-d.decimals_mean)
        hs = 0.5 * 10.0 ** (-d.decimals_sd)
        tg = T[(T.version == ver) & (T.table == tab) & (T.column == 1)].set_index("term")
        for arm in ("gpt_overview", "gpt_only"):
            pc, pse = tg.loc[arm, "coef"], tg.loc[arm, "se"]
            dec_c = len(str(pc).split(".")[1]) if "." in str(pc) else 0
            lo = d.loc[arm, "mean"] - hm[arm] - d.loc["control", "mean"] - hm["control"]
            hi = d.loc[arm, "mean"] + hm[arm] - d.loc["control", "mean"] + hm["control"]
            ok = lo - 0.5 * 10 ** -dec_c <= pc <= hi + 0.5 * 10 ** -dec_c
            lines.append("%s\t%s %s col 1 %s coef\tprinted %s\tfrom Table 2 [%.4f, %.4f]"
                         % ("PASS" if ok else "FAIL", ver, tab, arm, pc, lo, hi))
            ok_all &= ok
            for v in ("HC0", "HC1", "HC2", "HC3"):
                vals = [se_variants(sa, d.loc[arm, "n"], sc, d.loc["control", "n"])[v]
                        for sa, sc in itertools.product(
                            (d.loc[arm, "sd"] - hs[arm], d.loc[arm, "sd"] + hs[arm]),
                            (d.loc["control", "sd"] - hs["control"], d.loc["control", "sd"] + hs["control"]))]
                dec_s = len(str(pse).split(".")[1])
                ok = min(vals) - 0.5 * 10 ** -dec_s <= pse <= max(vals) + 0.5 * 10 ** -dec_s
                if v in ("HC1", "HC2"):
                    lines.append("%s\t%s %s col 1 %s SE (%s)\tprinted %s\tfrom Table 2 [%.4f, %.4f]"
                                 % ("PASS" if ok else "FAIL", ver, tab, arm, v, pse, min(vals), max(vals)))
                    ok_all &= ok
                else:  # diagnostic: is this variant ruled out by the printed digits?
                    lines.append("INFO\t%s %s col 1 %s SE (%s)\tprinted %s\tfrom Table 2 [%.4f, %.4f], %s"
                                 % (ver, tab, arm, v, pse, min(vals), max(vals), "consistent" if ok else "ruled out"))
        # R2 of column 1 over the corners of the rounding box (means and SDs at their bounds)
        arms = ["gpt_overview", "gpt_only", "control"]
        corners = []
        for signs in itertools.product((-1, 1), repeat=6):
            ms = [d.loc[x, "mean"] + signs[i] * hm[x] for i, x in enumerate(arms)]
            ss = [d.loc[x, "sd"] + signs[3 + i] * hs[x] for i, x in enumerate(arms)]
            corners.append(r2([d.loc[x, "n"] for x in arms], ms, ss))
        pr2 = tg.loc["gpt_overview", "r2"]
        ok = min(corners) - 0.0005 <= pr2 <= max(corners) + 0.0005
        lines.append("%s\t%s %s col 1 R2\tprinted %s\tfrom Table 2 [%.4f, %.4f]"
                     % ("PASS" if ok else "FAIL", ver, tab, pr2, min(corners), max(corners)))
        ok_all &= ok
        # Diagnostic only (p is too sensitive to rounded means): F-test of equal treatment effects, HC2
        dm = d.loc["gpt_overview", "mean"] - d.loc["gpt_only", "mean"]
        vv = d.loc["gpt_overview", "sd"] ** 2 / d.loc["gpt_overview", "n"] + d.loc["gpt_only", "sd"] ** 2 / d.loc["gpt_only", "n"]
        p = stats.f.sf(dm ** 2 / vv, 1, 382)
        lines.append("INFO\t%s %s col 1 p(GPT = GPT + Overview)\tprinted %s\tfrom rounded Table 2 means %.3f (diagnostic, not a check)"
                     % (ver, tab, tg.loc["gpt_overview", "p_equal"], p))
    txt = ("# Regression step checked on values the paper prints (published Table 2 against WP Tables 2-3 and "
           "published Table 4, column 1)\n" + "\n".join(lines) + "\n# %s\n" % ("ALL PASSED" if ok_all else "SOME FAILED"))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
