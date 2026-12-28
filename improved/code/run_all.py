"""Run the whole chain of study 280: python3 code/run_all.py <inputs folder> [--out <folder>] [--settings <file>]

<inputs folder> holds columns.tsv and the three record files it names (subjects, grades, question log).
Writes <out>/results.tsv (every coefficient of WP Tables 1-3, columns 1-3), <out>/main.txt and <out>/choices.tsv.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "out"))
    ap.add_argument("--settings", default=os.path.join(HERE, "settings.json"))
    a = ap.parse_args(argv)
    if not os.path.isdir(a.inputs):
        chain.stop("inputs folder not found: %s" % a.inputs)
    settings, raw = chain.load_settings(a.settings)
    data = chain.load_inputs(a.inputs, settings)
    frame, res = chain.run(data, settings)
    os.makedirs(a.out, exist_ok=True)
    res.to_csv(os.path.join(a.out, "results.tsv"), sep="\t", index=False, float_format="%.6f")
    with open(os.path.join(a.out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue\toptions\tplace_in_paper\n")
        for k, v in raw.items():
            f.write("%s\t%s\t%s\t%s\n" % (k, json.dumps(v["value"]), json.dumps(v.get("options", "")), v["place"]))
    m = res[(res.table == "Table1") & (res.column == 1)].set_index("term")
    cm = m.loc["gpt_overview", "control_mean"]
    lines = ["Main output: WP Table 1, column 1 (quality inside the frontier on the two treatment dummies, %s)"
             % settings["se_type"],
             "inputs folder: %s (numbers from made-up files are never numbers of the study)"
             % os.path.basename(os.path.normpath(a.inputs)),
             "N = %d, R2 = %.3f, control mean = %.3f, p(GPT = GPT + Overview) = %.3f"
             % (m.loc["gpt_overview", "n"], m.loc["gpt_overview", "r2"], cm, m.loc["gpt_overview", "p_equal"])]
    for t, lab in (("gpt_overview", "GPT + Overview"), ("gpt_only", "GPT Only")):
        lines.append("%-15s %.3f (%.3f), %.1f%% of the control mean"
                     % (lab, m.loc[t, "coef"], m.loc[t, "se"], 100 * m.loc[t, "coef"] / cm))
    txt = "\n".join(lines) + "\n"
    open(os.path.join(a.out, "main.txt"), "w").write(txt)
    sys.stdout.write(txt)


if __name__ == "__main__":
    main()
