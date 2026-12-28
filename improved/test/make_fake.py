"""Made-up records shaped like those the paper describes. They never give a number of the study.

python3 test/make_fake.py <out folder> [seed]

Sizes: 758 consultants; 385 inside the frontier (126 GPT + overview, 129 GPT only, 130 control) and 373 outside
(125, 119, 129), published version Table 1. Shares of the covariates near those of published Table 1 panel A.
Inside task: 18 questions, 90 minutes; assessment task: 3 questions (the count is not printed), 30 minutes.
Grades: 1 to 10, two graders per answered question, rows only for answered questions; about 3 percent of answered
questions carry one grade only. Some subjects never reach question 18 (blank time). Column names differ from ours
on purpose: columns.tsv maps them.
"""
import csv
import os
import sys

import numpy as np


def main(out, seed=280):
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    arms = {"inside": [("GPTplusOverview", 126), ("GPTOnly", 129), ("Control", 130)],
            "outside": [("GPTplusOverview", 125), ("GPTOnly", 119), ("Control", 129)]}
    lift = {"GPTplusOverview": 1.7, "GPTOnly": 1.5, "Control": 0.0}
    speed = {"GPTplusOverview": 0.78, "GPTOnly": 0.73, "Control": 1.0}
    subj, grades, qlog = [], [], []
    pid = 1000
    for exp, lst in arms.items():
        for arm, n in lst:
            for _ in range(n):
                pid += 1
                skill = rng.normal(0, 0.5)
                subj.append({
                    "ParticipantID": "P%05d" % pid, "Experiment": exp, "Condition": arm,
                    "Gender": rng.choice(["Female", "Male", "Prefer not to say"], p=[0.31, 0.67, 0.02]),
                    "EnglishProficiency": rng.choice(["Native", "Advanced", "Intermediate"], p=[0.57, 0.41, 0.02]),
                    "TenureYears": round(float(rng.gamma(2.0, 0.9)), 1),
                    "OfficeRegion": rng.choice(["Europe", "Middle East", "North America", "Asia Pacific",
                                                "Latin America"], p=[0.28, 0.05, 0.37, 0.22, 0.08]),
                    "TechOpenness_1to5": int(rng.integers(1, 6)),
                    "AutoShareNow": int(rng.integers(0, 101)), "JobAutomatable": int(rng.integers(1, 6)),
                    "FamTextGen": int(rng.integers(1, 6)), "FamImageGen": int(rng.integers(1, 6)),
                    "FamPromptEng": int(rng.integers(1, 6)), "FamLLM": int(rng.integers(1, 6)),
                    "ChatGPTUse": int(rng.integers(1, 6)),
                })
                for task, nq, limit, base, up in (("Assessment", 3, 1800, 4.6, 0.0),
                                                   ("Experimental", 18, 5400, 4.1, lift[arm])):
                    if exp == "outside" and task == "Experimental":
                        nq, limit, base = 6, 3600, 5.0  # a different task; must be left out by the filter
                    t = 0.0
                    per_q = (limit * 0.93 / nq) * (speed[arm] if task == "Experimental" else 1.0)
                    for q in range(1, nq + 1):
                        reached = t <= limit - 30
                        t_q = round(t, 1) if reached else ""
                        answered = int(reached and rng.random() < (0.93 if (task == "Experimental" and
                                                                              arm != "Control") else 0.85))
                        if q == 1 and task == "Assessment":
                            answered = 1  # N = 385 in column 2 of Tables 1-3: every subject has an assessment grade
                        if q == nq and task == "Experimental":
                            answered = int(reached)  # the long last question is always attempted if reached
                        qlog.append({"ParticipantID": "P%05d" % pid, "TaskName": task, "QNum": q,
                                     "Answered": answered, "SecondsAtQuestionStart": t_q})
                        if answered:
                            true = np.clip(base + up + skill + rng.normal(0, 0.6), 1, 10)
                            ng = 1 if rng.random() < 0.03 else 2
                            for g in rng.choice(["G01", "G02", "G03", "G04", "G05", "G06"], ng, replace=False):
                                grades.append({"Grader": g, "ParticipantID": "P%05d" % pid, "TaskName": task,
                                               "QNum": q,
                                               "Score_1to10": int(np.clip(round(true + rng.normal(0, 0.8)), 1, 10))})
                        t += per_q * rng.uniform(0.6, 1.4)
    rng.shuffle(grades)  # the real grade file has no known order
    for name, rows in (("enrollment_survey.csv", subj), ("grades_long.csv", grades), ("question_log.csv", qlog)):
        with open(os.path.join(out, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    cmap = [("subjects", "__file__", "enrollment_survey.csv"), ("grades", "__file__", "grades_long.csv"),
            ("questions", "__file__", "question_log.csv"),
            ("subjects", "subject_id", "ParticipantID"), ("subjects", "experiment", "Experiment"),
            ("subjects", "arm", "Condition"), ("subjects", "gender", "Gender"),
            ("subjects", "english", "EnglishProficiency"), ("subjects", "tenure_years", "TenureYears"),
            ("subjects", "office_region", "OfficeRegion"), ("subjects", "tech_openness", "TechOpenness_1to5"),
            ("subjects", "auto_share_now", "AutoShareNow"), ("subjects", "job_automatable", "JobAutomatable"),
            ("subjects", "fam_text_tools", "FamTextGen"), ("subjects", "fam_image_tools", "FamImageGen"),
            ("subjects", "fam_prompt_eng", "FamPromptEng"), ("subjects", "fam_llm_mechanics", "FamLLM"),
            ("subjects", "chatgpt_use", "ChatGPTUse"),
            ("grades", "subject_id", "ParticipantID"), ("grades", "task", "TaskName"), ("grades", "question", "QNum"),
            ("grades", "grader_id", "Grader"), ("grades", "grade", "Score_1to10"),
            ("questions", "subject_id", "ParticipantID"), ("questions", "task", "TaskName"),
            ("questions", "question", "QNum"), ("questions", "answered", "Answered"),
            ("questions", "reached_s", "SecondsAtQuestionStart"),
            ("values", "arm:gpt_overview", "GPTplusOverview"), ("values", "arm:gpt_only", "GPTOnly"),
            ("values", "arm:control", "Control"), ("values", "task:assessment", "Assessment"),
            ("values", "task:experimental", "Experimental")]
    with open(os.path.join(out, "columns.tsv"), "w") as f:
        f.write("role\tour_name\ttheir_name\n")
        for r in cmap:
            f.write("\t".join(r) + "\n")
    print("made-up files written: %d subjects, %d grade rows, %d question rows" % (len(subj), len(grades), len(qlog)))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 280)
