# Play Through or Go Long? Build-Up Under Pressure in the 2023/24 Bundesliga

Analysis of 2023/24 Bundesliga event data from IMPECT Open Data. Independent project.

## Question

When Bundesliga teams are pressed in their own defensive third, which ones keep playing through the press rather than going long, and are the possessions that follow those decisions associated with better outcomes?

## Key findings

- Under pressure, playing through has no clear cost on the pass itself (similar net value per pass), and possessions that start with a through pass produce a shot about 1.6 times as often as those that start by going long.
- Leverkusen and Bayern keep playing through most when pressed (73% and 71% of attempts; no other club is above 60%). Higher-placed clubs tend to play through more under pressure, though this is an association, not evidence that playing through causes a higher finish.
- Bochum's goalkeepers play 69% of the club's progression passes, 1.8 times the next club, and go long 86% of the time.

![Through share unpressured vs pressed, in final-table order](figures/table_dumbbell.png)

## What the analysis does

A progression attempt is defined as an open-play pass by an outfield player that starts in the defensive third and ends beyond it. Set pieces, attacking transitions, headers and passes by the team not credited with possession are excluded. Each attempt is classified as Through (a low pass) or Over (a lofted pass), and as pressed if IMPECT records any pressure on the passer. Each possession is assigned to a method by its first progression attempt.

The analysis compares the two methods at two horizons. IMPECT's Packing Expected Threat (pxT) measures the immediate value of the progressive pass, including the cost of losing the ball, while shot rate and expected goals measure outcomes across the possession as a whole. It then compares teams, relates build-up to the final league table, examines goalkeeper distribution and goal kicks separately, and closes with robustness checks on the defensive-third boundary, the goalkeeper exclusion and the transition exclusion, plus a limitations section.

## Data

The data is not included in this repository, in line with IMPECT's terms of use. Clone it next to this project:

    git clone https://github.com/ImpectAPI/open-data.git ../impect

The pipeline builds its tables in a DuckDB database at `../impect/impect.duckdb`. Set `IMPECT_DB` to use a different path.

IMPECT does not store KPI values of zero, so a missing KPI value is treated as 0.

## Reproducing the analysis

Requires Python 3.11 or later. Install the packages:

    pip install -r requirements.txt

Then run the full pipeline from the project directory:

    python run.py

It runs every step in order and rebuilds all figures and results in under a minute. The pipeline fails loudly if something is wrong: run.py checks for a missing or incomplete dataset before any step runs, and assertions in each script check sample sizes and that figure titles are supported by the data.

## Files

- `run.py` — runs the full pipeline
- `sql/` — builds the pass and possession tables
- `src/` — one script per section of the analysis
- `figures/` — charts
- `results/` — aggregated summary tables
- `report.md` — the written report

## Data source

Data provided by IMPECT.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/impect_logo_white.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/impect_logo_black.svg">
  <img src="assets/impect_logo_black.svg" alt="IMPECT" width="200">
</picture>
