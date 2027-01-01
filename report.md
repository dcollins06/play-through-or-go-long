# Play Through or Go Long? Build-Up Under Pressure in the 2023/24 Bundesliga

## Question and Motivation

When Bundesliga teams are pressed in their own defensive third, which ones keep playing through the press rather than going long, and are the possessions that follow those decisions associated with better outcomes?

The question has two parts. First, how much does pressure change each team’s willingness to play through the press rather than go long? Second, when teams choose one method or the other, how do the possessions that follow differ? That second question depends partly on how success is measured: a pass may improve a team’s immediate situation without leading to a productive attacking possession, while another may create less immediate value but lead to better outcomes later in the possession. Playing out from the back is often treated as the more sophisticated approach and going long as a concession, so I compared the two methods both in terms of the immediate value of the progression pass and what happens over the rest of the possession.

## Data, Definitions, and Preparation

The analysis uses IMPECT Open Data for the 2023/24 Bundesliga, which covers event data and event-level KPIs for all 306 matches. The key fields for this question are IMPECT's pass labels, its pressure value on the passer, its pitch zones, and its Packing Expected Threat (pxT) KPIs, which measure how an action changes a team's goal threat and its opponent's. IMPECT does not store KPI values of zero, so I treated a missing KPI value as 0 rather than dropping the pass.

I defined a progression attempt as an open-play pass by an outfield player that starts in the defensive third and ends beyond it. Each attempt is classified using IMPECT's pass label: a low pass is Through, while a chipped, diagonal or short aerial pass is Over. The distinction is based on the type of pass rather than its length, so passes classified as Over are not necessarily long passes. A pass counts as pressed if IMPECT records any pressure on the passer. Of the season's 291,267 passes, 29,083 start in the defensive third and end beyond it.

From those, I excluded set pieces, headers, goalkeeper passes, passes made during contested moments, and the first pass after a team wins the ball. I excluded headers as they are often a reaction to the ball's flight rather than a choice between methods. Goalkeepers go long far more often than outfield players and are analyzed separately later in the report. Passes made during contested moments or immediately after winning the ball are excluded as they are made under different constraints than a deliberate attempt to build out. The final sample contains 15,845 progression attempts.

For the possession-level analysis, I classified each possession using its first attempt to progress out of the defensive third. This avoids counting the same possession multiple times when a team first tries to play through, is forced backward, and later goes long, while keeping the comparison tied to the team’s initial progression decision.

## How Pressure Changes Build-Up Decisions

Across the league, 65% of progression attempts are played through rather than over. That share is 81% when the passer is not pressed and 54% when pressed.

![Through share at each pressure level](figures/pressure_levels.png)

**Figure 1: The First Sign of Pressure Brings the Biggest Shift to Going Long.** Each point shows the share of progression attempts played through at each pressure level as defined by IMPECT, with 95% confidence intervals and the number of passes at each level. Pressure levels of 60 and above account for only 139 passes and are not shown due to the small sample sizes.

As shown in the figure, the largest change happens when a player first comes under any pressure. The share of passes played through falls from 80.9% at pressure 0 to 61.0% at pressure 10, a drop of 19.9 percentage points. Each later step is between 2.3 and 5.3 points, with the share of through passes falling to 46.5% when pressure is 50. The first step is larger than all the later steps combined, suggesting that the presence of pressure matters more than its intensity, although teams become increasingly likely to go long as pressure increases.

![Team through share under pressure vs not under pressure](figures/team_pressure.png)

**Figure 2: Every Bundesliga Club Plays More Directly Under Pressure.** Each point represents a Bundesliga club. The dashed diagonal indicates an identical share of passes played through under pressure and not under pressure. Points below the line indicate a lower through-share under pressure. Leverkusen is shown in red.

As shown in the figure, every club falls below the diagonal, but the size of the drop varies substantially. League-wide, the percent of passes played through declines by 27.3 points when pressed, from 80.9% to 53.6%. When pressed, Leverkusen plays 73.9% of its progression attempts through while Bayern plays 70.9% through. Dortmund is next at 60.2%, and Mainz is lowest at 43.4%. Leverkusen also has the smallest drop (15.2 points), followed by Bayern (17.7). Augsburg has the largest drop (34.9 points, from 80.2% to 45.4%), with Wolfsburg close behind (34.8). Leverkusen and Bayern stand apart from the rest of the league in how much of their build-up survives pressure.

As shown in the figure, every club falls below the diagonal, but the size of the drop varies substantially. League-wide, the share of passes played through declines by 27.3 percentage points when pressed, from 80.9% to 53.6%. When pressed, Leverkusen plays 73.9% of its progression attempts through while Bayern plays 70.9% through. Dortmund is next at 60.2%, and Mainz is lowest at 43.4%. Leverkusen also has the smallest drop (15.2 points), followed by Bayern (17.7). Augsburg has the largest drop (34.9 points, from 80.2% to 45.4%), with Wolfsburg close behind (34.8). Leverkusen and Bayern stand apart from the rest of the league in how much of their build-up they keep on the ground under pressure.

## Immediate Value vs. Possession Outcomes

To evaluate whether playing through the press is associated with better outcomes, I examine the decision at two time horizons. First, I measure the immediate value of the progression pass using IMPECT's pxT KPIs. The attacking gain is the change in the team's own goal threat, and the opponent threat is the change in the opponent's goal threat from the pass and any resulting ball loss, where a positive value means more danger. The net value is the attacking gain minus the opponent threat. Second, I evaluate the outcome of the possession by measuring whether it produces a shot and the total expected goals (xG) it generates. xG estimates the probability that a shot results in a goal based on the characteristics of the chance.

![Pass value, shot rate and xG per possession](figures/value_outcomes.png)

**Figure 3: Possessions That Start by Playing Through Produce More Shots and More xG.** Red bars are passes played over and blue bars passes played through, with 95% confidence intervals. The left panel measures the net value of the progression pass itself, the center panel the proportion of possessions producing a shot, and the right panel the mean xG per possession. The three panels use different scales and should only be compared within each panel.

The immediate and possession-level measures point in different directions. Without pressure, playing long has a higher net value on the pass itself while under pressure, the two types of passes have very similar values. Possessions whose first progression attempt is a through pass end in shots more often and generate more xG in both contexts. The difference reflects the horizon each measure captures: pxT values the immediate state change created by the pass, while shot and xG outcomes capture what happens across the possession as a whole.

**Table 1: Value of the Progression Pass Split into Attacking Gain and Opponent Threat (values × 1,000)**

| Method | Context | Passes | Attacking gain | Opponent threat | Net value (95% interval) |
|---|---|---:|---:|---:|---:|
| Over | Not pressed | 1,298 | 2.65 | 0.67 | 1.97 (1.50–2.45) |
| Over | Pressed | 4,199 | 1.61 | 0.01 | 1.60 (1.44–1.76) |
| Through | Not pressed | 5,496 | 0.96 | −0.03 | 0.99 (0.95–1.04) |
| Through | Pressed | 4,852 | 1.34 | −0.20 | 1.54 (1.40–1.68) |

Splitting net value into its attacking and defensive components shows where the difference between the methods comes from. When not under pressure, a long pass is worth about twice as much as a through pass because of its larger attacking gain (2.65 compared with 0.96), which more than offsets the higher opponent threat it creates (0.67 compared with −0.03). Under pressure, the two are close and their confidence intervals overlap. Going long still has the higher attacking gain, but playing through lowers the opponent's threat more. This is consistent with the higher completion rate of through passes under pressure (84.9%, compared with 39.0% for long passes). When a through pass fails, however, it costs more. A failed through pass adds 2.68 (× 1,000) to the opponent's threat on average, 3.3 times as much as a failed long pass (0.81), possibly because failed through passes tend to give the ball back closer to the team's own goal.

A through pass is also worth more on average under pressure (1.54) than without it (0.99). Using IMPECT's bypassed-defenders KPI, 15.0% of pressed through passes go past at least one defender, compared with 3.1% of through passes not under pressure. That difference in bypassing accounts for about 88% of the observed gap in value. Among through passes that bypass no defender, passes under pressure and not under pressure have very similar values (0.93 compared with 0.90, with overlapping confidence intervals).

**Table 2: Possession Outcomes by First Progression Attempt**

| Method | Context | Possessions | Shot rate | Mean xG | xG per shot-producing possession |
|---|---|---:|---:|---:|---:|
| Over | Not pressed | 1,146 | 6.0% | 0.0071 | 0.118 |
| Over | Pressed | 3,791 | 4.8% | 0.0066 | 0.137 |
| Through | Not pressed | 4,459 | 9.6% | 0.0127 | 0.132 |
| Through | Pressed | 4,074 | 7.7% | 0.0106 | 0.139 |

Under pressure, possessions that start with a through pass produce a shot 1.6 times as often as those that start by going long, and generate 1.6 times as much xG per possession. However, among shot-producing possessions, xG is almost identical (0.139 vs 0.137). The possession-level advantage for playing through therefore appears to come primarily from reaching shooting situations more often rather than generating more xG among possessions that produce a shot.

## Do Teams That Keep Playing Through Get Better Outcomes?

To examine whether clubs that play through more often under pressure also have better possession outcomes, I compared each club's share of pressed possessions that start with a through pass with its shot rate and mean xG per possession, across 7,865 pressed possessions. Each comparison is summarized by a Pearson correlation, which ranges from −1 to 1 and measures the strength and direction of the linear relationship between two variables. Values near 0 indicate little linear relationship.

![Team through share vs possession outcomes](figures/team_outcomes.png)

**Figure 4: The Link Between Playing Through and Chances Rests Largely on Leverkusen and Bayern.** Each point represents one club and the horizontal axis is the share of pressed possessions that start with a through pass. Since each possession is counted once by its first progression attempt, these shares differ slightly from the attempt-level shares in Figure 2 (Leverkusen is at 71.9% here and 73.9% there). Leverkusen is shown in red.

Across all 18 clubs, both correlations are strong: 0.73 for shot rate and 0.82 for xG per possession (both p < 0.001). Two clubs drive much of this. Leverkusen and Bayern start 71.9% and 71.8% of their pressed possessions with through passes, respectively. Those two clubs also have the highest xG per possession (0.0175 and 0.0231). Bayern has the highest shot rate (12.6%), and Leverkusen the third-highest (8.7%, behind Stuttgart's 10.3%). Without them, both correlations are weaker and neither is statistically significant at the 5% level: 0.43 for shot rate (p = 0.098) and 0.48 for xG (p = 0.061). Leverkusen and Bayern therefore account for much of the strength of both relationships. Among the other 16 clubs, the correlations remain positive, but the evidence of a relationship is weaker.

Final position and pressed through share are associated (Spearman ρ = −0.74, p < 0.001), and the association holds even without Leverkusen and Bayern (ρ = −0.64, p = 0.008). This is an association across 18 clubs rather than evidence that playing through causes a higher finish, since better players are likely to make both more possible.

## Goalkeepers and Goal Kicks

Goalkeepers are excluded from the main sample, but they play a large part in some clubs' build-up. I analyzed goalkeeper progression passes separately, and classified goal kicks as short or long using IMPECT's pass-height label on the event that follows each kick.

![Goalkeeper share of progression passes and goal kicks played long](figures/goalkeepers.png)

**Figure 5: Bochum's Goalkeepers Play 64% of the Club's Progression Passes, 1.8 Times the Share of the Next-Highest Club.** The left panel shows each club's goalkeeper share of progression passes. The right panel shows the share of goal kicks played long, with 95% confidence intervals. Bochum is highlighted.

Goalkeepers go long far more often than outfield players, playing 19.0% of their progression passes through overall. Only 24.4% of their progression passes are played through when not pressed and 7.0% when pressed. Bochum stands out as its goalkeepers play 64.1% of the club's progression passes, compared with 34.7% for Augsburg, the club with the next-highest share. At the other end, Leverkusen's goalkeepers play the smallest share of progression passes of any club (17.1%). Bochum's goal kicks themselves, however, are not unusual: 49.2% of them go long, sixth-highest in the league. The percent of goal kicks that go long across the league ranges from 62.5% (Darmstadt) to 9.2% (Bayern).

**Table 3: Possession Outcomes After Goal Kicks**

| Goal kick | Goal kicks | Shot rate | Mean xG |
|---|---:|---:|---:|
| Short | 2,788 | 6.0% | 0.0105 |
| Long | 1,737 | 3.3% | 0.0042 |

Possessions that start with a short goal kick produce a shot 1.8 times as often as those that start with a long one, and generate 2.5 times as much xG per possession. Since the clubs that play short more often may also be better teams, I repeated the comparison within each club. Bayern was left out because it played only 19 long goal kicks, below the minimum of 20. Within clubs, short goal kicks are associated with a shot rate 2.4 percentage points higher and 0.0055 more xG per possession. The association therefore does not appear to come only from differences between clubs.

## What the Results Mean

The central question in this report has two parts: how teams change their approach when pressed, and whether continuing to play through the press is associated with better outcomes.

On the first part, every Bundesliga club becomes less likely to play through when pressed. The largest change comes at the first sign of pressure, from 81% when there is no pressure to 61% at the lowest pressure level, followed by a more gradual decline. Leverkusen and Bayern keep a greater share of their build-up on the ground under pressure than any other club.

On the second part, the answer depends on the time horizon over which the outcome is measured. On the pass itself, going long is worth more when not under pressure, and the two methods are similar under pressure. Over the entire possession, starting with a through pass is associated with more shots and more xG, and that advantage appears to come from reaching shooting situations more often rather than generating more xG once a possession produces a shot. Across clubs, the link between playing through under pressure and better possession outcomes rests largely on Leverkusen and Bayern, but even when excluding those two clubs, teams that play through more under pressure still tend to finish higher in the table. Goal kicks follow the same pattern as open play: possessions that start short are associated with more shots and more xG than those that start long, including within the same club.

The analysis therefore does not identify one universally better choice. Without pressure, playing over is associated with greater immediate value, while playing through is associated with stronger outcomes over the rest of the possession. Under pressure, playing through is associated with better possession outcomes despite the two methods having similar immediate values. However, these comparisons do not establish whether a team would benefit from playing through more often than it currently does.

## Limitations

Through passes and long passes are each chosen in different game situations, so the two groups are not directly comparable. Under pressure, IMPECT's expected-completion model rates the through passes that teams chose as far easier than the long passes they chose (82.1% compared with 35.2%), indicating substantial differences in the difficulty of the passes attempted. The better possession-level outcomes observed after through passes may therefore reflect the situations in which teams choose to play through rather than the choice itself. The analysis can show how outcomes differ between the two methods in the situations where teams actually used them, but it cannot determine what would have happened had a team chosen the other method in the same situation.

The data also have measurement limitations. IMPECT's pressure value runs from 0 to 100 and is based on the distance to the nearest opponent and the body part used, including the trajectory of the previous pass (IMPECT, *Documentation.pdf*, events table). It does not describe the shape of the press or the passing options available, so the analysis cannot account for whether a player had a realistic route through.

The team-level analysis is limited as well. Personnel, tactics and opponent quality are intertwined, and with only 18 clubs from one season, a few clubs can drive a correlation, as Leverkusen and Bayern do for shot rate and xG. Bochum's estimates are the least precise of any club, because its goalkeepers play most of its progression passes and only 454 outfield progression attempts remain in the main sample (13.4 per match, compared with 19.7 to 33.1 for other clubs).

## Next Steps

The most useful next step would be to account for factors that are determined before the choice of progression method is made, such as the score and time of the match, the opponent's quality and pressing style, and where the pass starts. These variables could help make the two methods more comparable without conditioning on characteristics that are part of the choice itself. This would not establish causality, but it would make the comparison less dependent on the different circumstances in which each method is used.

A second extension would be to pool multiple seasons, which would increase the sample size for the team-level analysis and help distinguish changes in a club's style from changes in its quality. Bochum's goalkeeper-led build-up, and how goal-kick choices respond to the opponent's press, would also be worth a closer look.

## Data Source

Data provided by IMPECT (IMPECT Open Data, Bundesliga 2023/24).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/impect_logo_white.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/impect_logo_black.svg">
  <img src="assets/impect_logo_black.svg" alt="IMPECT" width="200">
</picture>
