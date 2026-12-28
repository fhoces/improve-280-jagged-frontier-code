"""Chain of study 280, inside-the-frontier experiment: from the records the paper describes to Tables 1-3.

Written from the paper (HBS Working Paper 24-013, 2023, pages 5-12 and Tables 1-3; the 2026 published version where
the working paper is silent). Never run on the authors' data. Every open choice is read from code/settings.json.
"""
import csv
import os
import sys

import numpy as np
import pandas as pd

ROLES = ("subjects", "grades", "questions")
NEEDED = {
    "subjects": ["subject_id", "experiment", "arm", "gender", "english", "tenure_years", "office_region",
                 "tech_openness"],
    "grades": ["subject_id", "task", "question", "grader_id", "grade"],
    "questions": ["subject_id", "task", "question", "answered", "reached_s"],
}


def stop(msg):
    sys.stderr.write("STOP: " + msg + "\n")
    sys.exit(2)


def load_settings(path):
    with open(path) as f:
        raw = __import__("json").load(f)
    return {k: v["value"] for k, v in raw.items()}, raw


def load_inputs(folder, settings):
    """Read the three files named in <folder>/columns.tsv and rename their columns to ours."""
    cmap_path = os.path.join(folder, "columns.tsv")
    if not os.path.exists(cmap_path):
        stop("missing %s (role, our_name, their_name; our_name __file__ names the file)" % cmap_path)
    cmap = {r: {} for r in ROLES}
    files, vmap = {}, {}
    with open(cmap_path) as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["our_name"] == "__file__":
                files[row["role"]] = row["their_name"]
            elif row["role"] == "values":
                col, ours = row["our_name"].split(":", 1)
                vmap.setdefault(col, {})[row["their_name"]] = ours
            else:
                cmap[row["role"]][row["their_name"]] = row["our_name"]
    data = {}
    for role in ROLES:
        if role not in files:
            stop("columns.tsv names no file for %s" % role)
        p = os.path.join(folder, files[role])
        if not os.path.exists(p):
            stop("input file missing: %s" % p)
        df = pd.read_csv(p).rename(columns=cmap[role])
        need = NEEDED[role] + (settings["ai_exposure_controls"] if role == "subjects" else [])
        miss = [c for c in need if c not in df.columns]
        if miss:
            stop("%s lacks columns %s" % (files[role], miss))
        for col, m in vmap.items():
            if col in df.columns:
                df[col] = df[col].map(lambda v: m.get(v, v))
        data[role] = df
    return data


def question_grades(grades, settings):
    """One grade per subject, task and question: the mean of its graders' grades (WP page 9)."""
    g = grades.dropna(subset=["grade"])
    if ((g["grade"] < 1) | (g["grade"] > 10)).any():
        stop("a grade lies outside 1 to 10")
    per_q = g.groupby(["subject_id", "task", "question"])["grade"].agg(["mean", "count"]).reset_index()
    if settings["missing_grader"] == "drop_question":
        per_q = per_q[per_q["count"] >= settings["n_graders"]]
    return per_q.rename(columns={"mean": "qgrade", "count": "n_grades"})


def composite(per_q, questions, task, n_q, settings):
    """Composite quality of one task: mean of question grades over answered questions (default) or over n_q."""
    q = per_q[per_q["task"] == task]
    if settings["composite"] == "answered_only":
        return q.groupby("subject_id")["qgrade"].mean()
    if settings["composite"] == "blanks_as_zero":
        if n_q is None:
            n_q = questions[questions["task"] == task]["question"].nunique()
        return q.groupby("subject_id")["qgrade"].sum() / n_q
    stop("unknown composite rule %s" % settings["composite"])


def completion(questions, task, n_q):
    q = questions[questions["task"] == task]
    if n_q is None:
        n_q = q["question"].nunique()
    return q.groupby("subject_id")["answered"].sum() / n_q


def timing(questions, task, last_q, limit_s, settings):
    """Seconds from task start to reaching the last question; the time limit when never reached (switch)."""
    q = questions[questions["task"] == task]
    if last_q is None:
        last_q = q["question"].max()
    t = q[q["question"] == last_q].set_index("subject_id")["reached_s"]
    subjects = q["subject_id"].unique()
    t = t.reindex(subjects)
    if settings["timing_unreached"] == "cap":
        t = t.fillna(limit_s)
    return t


def build_frame(data, settings):
    """One row per subject of the kept experiment, with outcomes, arm dummies and covariates."""
    s = data["subjects"]
    s = s[s["experiment"] == settings["experiment_kept"]].copy()
    if s["subject_id"].duplicated().any():
        stop("a subject appears twice in the subjects file")
    arms = settings["arms"]
    bad = set(s["arm"]) - set(arms)
    if bad:
        stop("unknown arm values %s" % sorted(bad))
    ids = s["subject_id"]
    gr = data["grades"][data["grades"]["subject_id"].isin(ids)]
    qs = data["questions"][data["questions"]["subject_id"].isin(ids)]
    per_q = question_grades(gr, settings)
    n_exp = settings["n_questions_experimental"]
    out = s.set_index("subject_id")
    out["quality"] = composite(per_q, qs, "experimental", n_exp, settings)
    out["assessment"] = composite(per_q, qs, "assessment", None, settings)
    out["completion"] = completion(qs, "experimental", n_exp)
    out["completion_assess"] = completion(qs, "assessment", None)
    out["timing"] = timing(qs, "experimental", settings["timing_last_question"],
                           settings["time_limit_experimental_s"], settings)
    out["timing_assess"] = timing(qs, "assessment", None, settings["time_limit_assessment_s"], settings)
    out["gpt_overview"] = (out["arm"] == "gpt_overview").astype(float)
    out["gpt_only"] = (out["arm"] == "gpt_only").astype(float)
    out["female"] = (out["gender"] == settings["female_value"]).astype(float)
    out["english_native"] = (out["english"] == settings["english_native_value"]).astype(float)
    out["low_tenure"] = (out["tenure_years"] <= settings["low_tenure_max_years"]).astype(float)
    out["location"] = out["office_region"].isin(settings["location_regions"]).astype(float)
    out["tech_openness_d"] = (out["tech_openness"] >= settings["tech_open_cut"]).astype(float)
    return out.reset_index()


def ols(df, y, xs, se_type):
    """OLS with a constant and a heteroskedasticity-robust variance. Rows with a blank in y or xs are refused."""
    d = df[[y] + xs]
    if d.isna().any().any():
        cols = d.columns[d.isna().any()].tolist()
        stop("blank values in %s for %s: no row is dropped in silence" % (cols, y))
    Y = d[y].to_numpy(float)
    X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in xs])
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ Y
    e = Y - X @ b
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    if se_type == "HC0":
        w = e ** 2
    elif se_type == "HC1":
        w = e ** 2 * n / (n - k)
    elif se_type == "HC2":
        w = e ** 2 / (1 - h)
    elif se_type == "HC3":
        w = e ** 2 / (1 - h) ** 2
    else:
        stop("unknown se_type %s" % se_type)
    V = XtX_inv @ (X.T * w) @ X @ XtX_inv
    r2 = 1 - (e @ e) / ((Y - Y.mean()) @ (Y - Y.mean()))
    names = ["const"] + xs
    res = {"coef": dict(zip(names, b)), "se": dict(zip(names, np.sqrt(np.diag(V)))), "n": n, "r2": r2}
    # Wald F-test that the two treatment coefficients are equal, same robust variance, F(1, n - k).
    if "gpt_overview" in xs and "gpt_only" in xs:
        from scipy import stats
        r = np.zeros(k)
        r[names.index("gpt_overview")] = 1.0
        r[names.index("gpt_only")] = -1.0
        F = (r @ b) ** 2 / (r @ V @ r)
        res["p_equal"] = float(stats.f.sf(F, 1, n - k))
    return res


COVS = ["female", "english_native", "low_tenure", "location", "tech_openness_d"]


def specs(settings):
    """Columns 1-3 of WP Tables 1 (quality), 2 (completion) and 3 (timing)."""
    t = ["gpt_overview", "gpt_only"]
    ai = list(settings["ai_exposure_controls"])
    return [
        ("Table1", 1, "quality", t),
        ("Table1", 2, "quality", t + ["assessment"] + COVS),
        ("Table1", 3, "quality", t + ["assessment"] + COVS + ai),
        ("Table2", 1, "completion", t),
        ("Table2", 2, "completion", t + ["assessment"] + COVS),
        ("Table2", 3, "completion", t + ["assessment"] + COVS + ["completion_assess"] + ai),
        ("Table3", 1, "timing", t),
        ("Table3", 2, "timing", t + ["assessment"] + COVS),
        ("Table3", 3, "timing", t + ["assessment"] + COVS + ["timing_assess"] + ai),
    ]


def run(data, settings):
    frame = build_frame(data, settings)
    rows = []
    for table, col, y, xs in specs(settings):
        f = frame
        if y == "timing" and settings["timing_unreached"] == "drop":
            f = frame.dropna(subset=["timing"])
            sys.stderr.write("timing: %d subjects dropped for not reaching the last question\n" % (len(frame) - len(f)))
        r = ols(f, y, xs, settings["se_type"])
        cmean = f.loc[f["arm"] == "control", y].mean()
        for term in ["gpt_overview", "gpt_only"] + [x for x in xs if x not in ("gpt_overview", "gpt_only")]:
            rows.append({"table": table, "column": col, "outcome": y, "term": term,
                         "coef": r["coef"][term], "se": r["se"][term], "n": r["n"], "r2": r["r2"],
                         "p_equal": r.get("p_equal"), "control_mean": cmean})
    return frame, pd.DataFrame(rows)
