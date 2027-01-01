# Play Through or Go Long? Build-Up Under Pressure in the 2023/24 Bundesliga

Analysis of 2023/24 Bundesliga event data from IMPECT Open Data. Independent project.

## Question

When Bundesliga teams are pressed in their own defensive third, which ones keep playing through the press rather than going long, and are the possessions that follow those decisions associated with better outcomes?

![Team through share under pressure vs not under pressure](figures/team_pressure.png)

![Pass value, shot rate and xG per possession, by method and pressure](figures/value_outcomes.png)

## Key findings

- Every Bundesliga club becomes less likely to play through when pressed. The largest change comes at the first sign of pressure, from 81% when there is no pressure to 61% at the lowest pressure level, followed by a more gradual decline.
- Leverkusen and Bayern keep far more of their build-up on the ground when under pressure than any other club: when pressed, Leverkusen plays 73.9% of its progression attempts through with Bayern next at 70.9%.
- On the pass itself, going long is worth more when not under pressure, and the two methods are similar under pressure. Over the entire possession, starting with a through pass is associated with more shots and more xG: under pressure, those possessions produce a shot 1.6 times as often and generate 1.6 times the xG. That advantage appears to come from reaching shooting situations more often rather than creating higher quality chances once a shot occurs.
- Across clubs, the link between playing through under pressure and better possession outcomes rests largely on Leverkusen and Bayern. However, clubs that play through more under pressure still tend to finish higher in the table without them (Spearman ρ = −0.64, p = 0.008). This is an association, not evidence that playing through causes a higher table position.
- Bochum's goalkeepers play 64.1% of the club's progression passes, 1.8 times any other club. Possessions that start with a short goal kick are associated with more shots and higher xG values than those that start long, both across and within clubs.

## What the analysis does

A progression attempt is an open-play pass by an outfield player that starts in the defensive third and ends beyond it. Set pieces, headers, goalkeeper passes, passes made during contested moments, and the first pass after a team wins the ball are excluded, leaving 15,845 progression attempts. Each attempt is classified using IMPECT's pass label: a low pass is Through, while a chipped, diagonal or short aerial pass is Over. A pass counts as pressed if IMPECT records any pressure on the passer. Each possession is classified by its first attempt to progress out of the defensive third.

The analysis compares the two methods at two time horizons. IMPECT's Packing Expected Threat (pxT) KPIs measure the immediate value of the progression pass, split into attacking gain and opponent threat, while shot rate and expected goals (xG) measure what happens across the entire possession. It then compares clubs, relates pressed through share to final league position, and analyzes goalkeepers and goal kicks separately. The outcome comparisons are associations, not causual effects, as through passes and long passes are chosen in different situations.

## Data

The data is not included in this repository, in line with IMPECT's terms of use. Clone it next to this project:

    git clone https://github.com/ImpectAPI/open-data.git ../impect

The analysis builds its tables in a DuckDB database at `../impect/impect.duckdb`, created if it does not exist. Set `IMPECT_DB` (or pass `--db PATH`) to use a different file.

IMPECT does not store KPI values of zero, so a missing KPI value is treated as 0 rather than dropping the pass.

## Reproducing the analysis

Requires Python 3.11 or later. Install the packages:

    pip install -r requirements.txt

Then run the full analysis from the project directory:

    python analysis.py

It runs every section in order and rebuilds all figures and results in under a minute. It stops with a clear message if something is wrong: it checks for a missing or incomplete dataset before anything runs, and checks throughout confirm sample sizes and that figure titles are supported by the data.

## Files

- `analysis.py` — the full analysis, in numbered sections from loading the data to the figures and results
- `sql/` — one SQL file per table, called from `analysis.py`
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
