# Improvement of "Navigating the Jagged Technological Frontier" (Dell'Acqua, McFowland, Mollick, Lifshitz-Assaf, Kellogg, Rajendran, Krayer, Candelon and Lakhani)

Harvard Business School Working Paper 24-013, September 2023 (published in Organization Science 37(2), 2026).

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, from the records the paper describes to its Tables 1 to 3 (columns 1 to 3), tested on made-up files only. The target is
the working paper's Table 1, column 1. Everything is in `improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The working paper**: https://www.hbs.edu/ris/Publication%20Files/24-013_d9b45b68-9e74-42d6-a1c6-c72fb70c7282.pdf. The authors published
  no code and no data for it. Section 2 of the report lists the places searched.
- **The published version**: https://doi.org/10.1287/orsc.2025.21838 (its online appendix is on that page).
- **The records** (enrollment survey, graders' grades, question log): collected by the firm where the experiment ran and held by the authors.
  Not public.

## Running

Python 3 with numpy, pandas and scipy (statsmodels for the tests). From `improved/`:

    python3 test/make_fake.py test/made_up
    python3 code/run_all.py test/made_up
    python3 test/run_tests.py

The command for the authors' records is in section 8 of the report.
