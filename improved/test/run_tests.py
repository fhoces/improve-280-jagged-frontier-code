"""Tests of the chain of study 280 on made-up files. python3 test/run_tests.py [--out out/checks.txt]

1. An independent computation (plain loops for the grades, statsmodels for the regressions) must agree with
   code/ to less than 0.000005 for WP Tables 1-3 columns 1 to 3 (column 3 added at the second check).
2. Coefficients on the dummies alone must equal differences of arm means.
3. Sizes: 385 subjects inside the frontier, arms 126, 129, 130.
4. A missing input must stop with a clear message.
5. Six planted errors (log/frozen.txt) must each make a check fail.
Made-up data never give a number of the study.
"""
import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile
from collections import defaultdict

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = os.path.join(ROOT, "code")
TOL = 0.000005
LINES = []


def log(name, a, b, ok):
    LINES.append("%s\t%s\t%s\t%s" % ("PASS" if ok else "FAIL", name, a, b))
    return ok


def load_chain(src_text=None):
    """Load code/chain.py, optionally with a planted change of its source text."""
    src = open(os.path.join(CODE, "chain.py")).read()
    if src_text is not None:
        old, new = src_text
        if old not in src:
            raise RuntimeError("planted error could not be placed: %r" % old[:60])
        src = src.replace(old, new)
    spec = importlib.util.spec_from_loader("chain_t", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(src, "chain_t", "exec"), mod.__dict__)
    return mod


AI7 = ["auto_share_now", "job_automatable", "fam_text_tools", "fam_image_tools", "fam_prompt_eng",
       "fam_llm_mechanics", "chatgpt_use"]


def independent(folder, settings):
    """Our second computation, written apart from code/: dicts and loops, then statsmodels with HC1."""
    cm = pd.read_csv(os.path.join(folder, "columns.tsv"), sep="\t")
    f = {r.role: r.their_name for r in cm.itertuples() if r.our_name == "__file__"}
    ren = defaultdict(dict)
    val = defaultdict(dict)
    for r in cm.itertuples():
        if r.role == "values":
            c, o = r.our_name.split(":")
            val[c][r.their_name] = o
        elif r.our_name != "__file__":
            ren[r.role][r.their_name] = r.our_name
    S = pd.read_csv(os.path.join(folder, f["subjects"])).rename(columns=ren["subjects"])
    G = pd.read_csv(os.path.join(folder, f["grades"])).rename(columns=ren["grades"])
    Q = pd.read_csv(os.path.join(folder, f["questions"])).rename(columns=ren["questions"])
    for d in (S, G, Q):
        for c, m in val.items():
            if c in d:
                d[c] = d[c].replace(m)
    S = S[S.experiment == "inside"].set_index("subject_id")
    keep = set(S.index)
    # grades: per (subject, task, question) list of grades, then mean per question, then mean over questions
    by_q = defaultdict(list)
    for r in G.itertuples():
        if r.subject_id in keep:
            by_q[(r.subject_id, r.task, r.question)].append(r.grade)
    comp = defaultdict(list)
    for (sid, task, q), gs in by_q.items():
        comp[(sid, task)].append(sum(gs) / len(gs))
    S["quality"] = [np.mean(comp[(i, "experimental")]) for i in S.index]
    S["assessment"] = [np.mean(comp[(i, "assessment")]) for i in S.index]
    Qe = Q[(Q.task == "experimental") & Q.subject_id.isin(keep)]
    S["completion"] = Qe.groupby("subject_id").answered.sum().reindex(S.index) / 18.0
    last = Qe[Qe.question == 18].set_index("subject_id").reached_s.reindex(S.index)
    S["timing"] = last.fillna(5400.0)
    # column 3 (added at the second check, 2026-12-28): assessment completion over its 3 questions, assessment
    # timing to its last question (30-minute cap), the seven AI-exposure items entered as given
    Qa = Q[(Q.task == "assessment") & Q.subject_id.isin(keep)]
    S["completion_assess"] = Qa.groupby("subject_id").answered.sum().reindex(S.index) / 3.0
    S["timing_assess"] = Qa[Qa.question == 3].set_index("subject_id").reached_s.reindex(S.index).fillna(1800.0)
    S["gpt_overview"] = (S.arm == "gpt_overview") * 1.0
    S["gpt_only"] = (S.arm == "gpt_only") * 1.0
    S["female"] = (S.gender == "Female") * 1.0
    S["english_native"] = (S.english == "Native") * 1.0
    S["low_tenure"] = (S.tenure_years <= 1.0) * 1.0
    S["location"] = S.office_region.isin(["Europe", "Middle East"]) * 1.0
    S["tech_openness_d"] = (S.tech_openness >= 4) * 1.0
    out = {}
    covs = ["assessment", "female", "english_native", "low_tenure", "location", "tech_openness_d"]
    for tab, y in (("Table1", "quality"), ("Table2", "completion"), ("Table3", "timing")):
        extra = {"Table1": [], "Table2": ["completion_assess"], "Table3": ["timing_assess"]}[tab]
        for col, xs in ((1, ["gpt_overview", "gpt_only"]), (2, ["gpt_overview", "gpt_only"] + covs),
                        (3, ["gpt_overview", "gpt_only"] + covs + extra + AI7)):
            m = sm.OLS(S[y], sm.add_constant(S[xs])).fit(cov_type="HC1")
            for t in ("gpt_overview", "gpt_only"):
                out[(tab, col, t)] = (m.params[t], m.bse[t], int(m.nobs))
    return S, out


def compare(res, ind, tag):
    ok = True
    for (tab, col, t), (b, se, n) in ind.items():
        r = res[(res.table == tab) & (res.column == col) & (res.term == t)].iloc[0]
        ok &= log("%s %s col %d %s coef" % (tag, tab, col, t), "%.6f" % r.coef, "%.6f" % b, abs(r.coef - b) < TOL)
        ok &= log("%s %s col %d %s se" % (tag, tab, col, t), "%.6f" % r.se, "%.6f" % se, abs(r.se - se) < TOL)
        ok &= log("%s %s col %d N" % (tag, tab, col), int(r.n), n, int(r.n) == n == 385)
    return ok


def run_chain(mod, folder, settings_over=None):
    settings, _ = mod.load_settings(os.path.join(CODE, "settings.json"))
    if settings_over:
        settings.update(settings_over)
    data = mod.load_inputs(folder, settings)
    return mod.run(data, settings)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "checks.txt"))
    a = ap.parse_args()
    tmp = tempfile.mkdtemp()
    fake = os.path.join(tmp, "fake")
    subprocess.run([sys.executable, os.path.join(ROOT, "test", "make_fake.py"), fake], check=True,
                   stdout=subprocess.DEVNULL)
    chain = load_chain()
    settings, _ = chain.load_settings(os.path.join(CODE, "settings.json"))
    frame, res = run_chain(chain, fake)
    S, ind = independent(fake, settings)
    all_ok = compare(res, ind, "independent")

    # 2. dummies alone = differences of arm means
    for tab, y in (("Table1", "quality"), ("Table2", "completion"), ("Table3", "timing")):
        mu = S.groupby("arm")[y].mean()
        for t in ("gpt_overview", "gpt_only"):
            r = res[(res.table == tab) & (res.column == 1) & (res.term == t)].iloc[0]
            d = mu[t] - mu["control"]
            all_ok &= log("%s col 1 %s = difference of arm means" % (tab, t), "%.6f" % r.coef, "%.6f" % d,
                          abs(r.coef - d) < TOL)
        r = res[(res.table == tab) & (res.column == 1)].iloc[0]
        all_ok &= log("%s control mean" % tab, "%.6f" % r.control_mean, "%.6f" % mu["control"],
                      abs(r.control_mean - mu["control"]) < TOL)

    # 3. sizes of the made-up files against the paper's design
    sizes = frame.groupby("arm").size().to_dict()
    all_ok &= log("arm sizes inside the frontier", sizes, "{control: 130, gpt_only: 129, gpt_overview: 126}",
                  sizes == {"control": 130, "gpt_only": 129, "gpt_overview": 126})

    # 4. a missing input stops with a clear message
    os.rename(os.path.join(fake, "grades_long.csv"), os.path.join(fake, "grades_long.bak"))
    p = subprocess.run([sys.executable, os.path.join(CODE, "run_all.py"), fake, "--out", os.path.join(tmp, "o")],
                       capture_output=True, text=True)
    all_ok &= log("missing grades file stops", "exit %d" % p.returncode, "STOP in message",
                  p.returncode == 2 and "STOP: input file missing" in p.stderr)
    os.rename(os.path.join(fake, "grades_long.bak"), os.path.join(fake, "grades_long.csv"))

    # 5. planted errors: each must make a check fail
    plants = [
        ("P1 outside-the-frontier subjects kept",
         ('s = s[s["experiment"] == settings["experiment_kept"]].copy()', 's = s.copy()'), None),
        ("P2 first grader only",
         ('g = grades.dropna(subset=["grade"])',
          'g = grades.dropna(subset=["grade"]).sort_values("grader_id").groupby(["subject_id", "task", "question"]).head(1)'),
         None),
        ("P3 blanks counted as zero", None, {"composite": "blanks_as_zero"}),
        ("P4 treatment labels swapped",
         ('out["gpt_overview"] = (out["arm"] == "gpt_overview").astype(float)\n    out["gpt_only"] = (out["arm"] == "gpt_only")',
          'out["gpt_overview"] = (out["arm"] == "gpt_only").astype(float)\n    out["gpt_only"] = (out["arm"] == "gpt_overview")'),
         None),
        ("P5 subjects who never reached question 18 dropped from timing", None, {"timing_unreached": "drop"}),
        ("P6 mean over grade rows, not over question means",
         ('per_q = g.groupby(["subject_id", "task", "question"])["grade"].agg(["mean", "count"]).reset_index()',
          'per_q = g.assign(mean=g["grade"], count=1)[["subject_id", "task", "question", "mean", "count"]]'), None),
    ]
    for name, src, over in plants:
        mod = load_chain(src)
        save = list(LINES)
        try:
            _, r = run_chain(mod, fake, over)
            caught = not compare(r, ind, "planted")
        except SystemExit:
            caught = True
        del LINES[:]
        LINES.extend(save)
        all_ok &= log("planted error must fail: " + name, "caught" if caught else "NOT CAUGHT", "caught", caught)

    # 6. the comparison with the printed numbers must fail on made-up files
    o = os.path.join(tmp, "o2")
    subprocess.run([sys.executable, os.path.join(CODE, "run_all.py"), fake, "--out", o], check=True,
                   stdout=subprocess.DEVNULL)
    p = subprocess.run([sys.executable, os.path.join(ROOT, "test", "compare_to_paper.py"),
                        os.path.join(o, "results.tsv")], capture_output=True, text=True)
    all_ok &= log("comparison with the paper fails on made-up files", "exit %d" % p.returncode, "exit 1",
                  p.returncode == 1 and "NOT A MATCH" in p.stdout)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        f.write("# Checks of study 280 on made-up files (never the authors' data). result, check, ours, other\n")
        f.write("\n".join(LINES) + "\n")
        f.write("# ALL %s: %d checks\n" % ("PASSED" if all_ok else "FAILED", len(LINES)))
    print("%s: %d checks, %d failed" % ("ALL PASSED" if all_ok else "FAILED", len(LINES),
                                         sum(l.startswith("FAIL") for l in LINES)))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
