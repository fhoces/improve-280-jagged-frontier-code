# Improvement report: Navigating the Jagged Technological Frontier

| | |
|---|---|
| Study | Navigating the Jagged Technological Frontier: Field Experimental Evidence of the Effects of Artificial Intelligence on Knowledge Worker Productivity and Quality |
| Authors | Fabrizio Dell'Acqua, Edward McFowland III, Ethan Mollick, Hila Lifshitz-Assaf, Katherine C. Kellogg, Saran Rajendran, Lisa Krayer, François Candelon and Karim R. Lakhani, 2023 |
| Version used | Harvard Business School Working Paper 24-013, September 2023 (https://www.hbs.edu/ris/Publication%20Files/24-013_d9b45b68-9e74-42d6-a1c6-c72fb70c7282.pdf); the published version, Organization Science 37(2), 2026 (https://doi.org/10.1287/orsc.2025.21838), where the working paper is silent |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code written from the paper, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 4.55 dollars at API list prices: 2.78 for the searches, the code and its checks and 1.77 for the second check and this repository |

## 1. Summary
The authors published no data and no code, and the records of the experiment are held by the authors. This repository adds code, written from the paper, that goes from the records the paper describes (an enrollment survey, the graders' grades, a log of questions) to the paper's main result: the effect of GPT-4 access on the quality of consultants' work inside the frontier (Table 1, column 1), with the completion and timing results beside it. The code has been tested on made-up files only, so it computes no number of the study; whoever holds the records can run it in one command and compare with the printed tables.

The target is the working paper's Table 1, column 1 (page 34): 1.746 (standard error 0.074) for GPT + Overview and 1.556 (0.080) for GPT Only, over a control mean of 4.099, with two graders per answer. The published version grades each answer with three graders and prints 1.482 (0.061); that number is not the target of this repository.

## 2. What the authors published
The paper and, since March 2026, its journal version. No data, code or result files. Searched on 28 December 2026: DataCite (no candidate); GitHub repositories and code (citations and one third-party guide, nothing of the authors); the Crossref record of the journal article (no link to a dataset); the journal version as a PDF on the authors' school site (no data or code statement; it points only to an online appendix on the journal's page); Harvard Dataverse (the search refused the script); the pre-registration on OSF (refused, not public); openICPSR (server error). The journal's article page, which holds the online appendix, refused the script on 1 December 2026 and was not opened in a browser.

## 3. What was improved
`code/` holds the chain. It reads the three record files through a column map, so the authors' own column names can be used without editing the code. It averages the graders' grades on each question, averages the question grades over the answered questions into a composite quality score, computes the share of the 18 questions answered and the seconds taken to reach the last question, builds the five binary covariates of the paper's footnote 9, and runs the nine regressions of Tables 1 to 3 (columns 1 to 3) with robust standard errors and the test that the two treatments have equal effects. Every choice the paper leaves open is a named switch in `code/settings.json`, with its place in the paper.

`test/` holds the made-up files (same sizes as the experiment: 385 consultants inside the frontier in arms of 126, 129 and 130, and 373 outside), a second computation written apart from the code, six planted errors, a check of the regression step on values the paper prints, and a script that compares a run with the printed tables.

## 4. How it was checked
- On the made-up files, a second computation (plain loops for the grades, a standard statistics library for the regressions) agrees with the code to less than 0.000005 for every treatment coefficient and standard error of columns 1 to 3 of Tables 1 to 3. 72 checks, all passed. Column 3 was added to this computation at the second check.
- Six planted errors are each caught: keeping the subjects of the other experiment, using one grader only, counting blank answers as zero, swapping the two treatment labels, dropping subjects who never reached the last question, and averaging over grade rows instead of question grades.
- On values the paper prints: the published version's Table 2 gives the size, mean and standard deviation of each arm. From them alone, column 1 of the completion and timing tables (the same in both versions) and of the published quality table is recovered within the rounding of the printed values: coefficients, standard errors and R2. The printed timing standard errors rule out the HC0 and HC3 robust variants and the non-robust one; they fit HC1 (the default here) or HC2. This check is arithmetic on printed results: it tests the regression step only and carries no level.
- A clean copy run from scratch gives identical outputs.
- Second check, by a new agent that had not seen the code: its own computation, written from the paper, gives the same coefficients, standard errors, R2, test of equal effects, control mean and number of observations as the code for columns 1 to 3 of Table 1 and column 1 of Tables 2 and 3. Two errors it planted (Low Tenure as under one year, Location as Europe only) are caught by the tests. A third, an error in column 3 only, passed the first tests; column 3 was then added to the second computation, and it is now caught.
- The comparison with the printed tables fails on made-up files, as it must.
- Not done: no run on the authors' records. That is the check that matters, and only the authors can do it.

## 5. What it does not do
It computes no number of the study. It does not grade answers: the grades by human graders are inputs. It leaves out the GPT-4 grades of column 4 of Table 1 (a step that needs a paid model) and the outside-the-frontier experiment. The record layouts are inferred from the paper; the real files may be organised differently and then need a different column map.

## 6. Choices the paper does not state
Each is a switch in `code/settings.json`, listed with its place in the paper in `out/choices.tsv`.
- Composite quality: mean over answered questions (default) or over all 18 with a blank as zero. The paper says only that unanswered questions were not graded and that scores were "averaged across all questions".
- Graders: two per answer in the working paper, three in the published version, which prints a lower effect (1.482 against 1.746) and a higher control mean (4.375 against 4.099). The working paper's number needs the grades as they stood in 2023.
- An answered question with a missing grade: kept with the grades present (default) or dropped.
- Timing of a subject who never reached the last question: the 90-minute limit (default, since every column has 385 observations) or dropped.
- Robust standard errors: HC1 (default); the printed timing errors also allow HC2.
- Tech Openness: the paper says "higher receptivity to technology"; the cut on the survey item is a switch (4 or more on 1 to 5). Neither version names the item or its scale. The working paper lists an innovativeness scale among the survey's measures (page 5), so another item, another scale or a split at the median is as likely.
- Column 3 controls: the working paper names three groups (familiarity with AI, ChatGPT use, perceptions of AI's automation abilities) and no items. The seven items listed in the published Table 4 notes are used: they fall in those three groups. The working paper does not state them; they are the authors' later description of the same controls.

## 7. How to get the data
The enrollment survey, the graders' grades and the question log were collected by the firm where the experiment ran and passed to the authors. They are not public. Access would have to be asked of the authors. Nothing was obtained. The repository holds no data.

## 8. How to run it
Python 3.11 with numpy, pandas and scipy (statsmodels for the tests). From the folder `improved/`:

    python3 test/make_fake.py test/made_up        # writes the made-up files beside test/made_up/columns.tsv
    python3 code/run_all.py test/made_up          # the chain on made-up files; numbers of no study
    python3 test/run_tests.py                     # 72 checks, six planted errors
    python3 test/printed_check.py                 # the regression step on printed means and SDs

With the authors' records: put the three files and a `columns.tsv` that maps their column names in one folder, run `python3 code/run_all.py <that folder>`, then `python3 test/compare_to_paper.py out/results.tsv` to compare with the printed tables.

## 9. Files
`improved/code/`: the chain (`chain.py`), the one command (`run_all.py`) and every open choice (`settings.json`). `improved/test/`: the generator of the made-up files and their column map, the tests, the printed targets and the printed means and SDs used by the check on printed values. `improved/out/`: the outputs on made-up files, the choices with their place in the paper, and the checks. `improved/inputs/SOURCES.tsv`: the sources and the records the chain needs.

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.
