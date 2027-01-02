# Methodology

## The question

Before a match, a coach wants to know what the other team does with its utility, and which of those habits is safe to plan around. Counting is easy. The risk is a pattern that looks strong on a few maps and is gone by the next one. YOIMIYA therefore tests each habit before it reaches the brief.

## From events to rounds

`etl/extract.py` streams the GRID event feed and the position supplement of each series and keeps one record per round: lineups, sides, ability casts, kills, plants and buy-phase state. Each cast is placed where its caster stood, using the nearest recorded frame. A position is never interpolated across a gap.

We kept 40,591 rounds on 1,983 valid maps, from 160 teams, between January 16, 2025 and September 3, 2026. Rebuilt scores match GRID's final score on 1,980 of those maps.

**Setups.** Abilities placed before the round are ordinary GRID events in freeze time. The supplement also has 113,918 records marked `in_grid: false`, which look like missing setups. We checked: 113,489 of them fire in the second before freeze time starts and none fire during it. They come from the round reset, so we leave them out.

**Round numbers.** GRID's round ids skip a number on 25 maps, so we number rounds by the score. Pistol rounds are the first round and the first one after the teams swap sides.

**Charges.** `etl/ledger.py` starts from the snapshot at the end of freeze time and subtracts every use. At each plant GRID gives a second snapshot, and the two agree in 95.9% of 242,651 checks. Most of the rest are charges that refill mid-round.

## Finding habits

For each team, map, side, agent, ability and phase, `etl/patterns.py` groups casts by place and counts the rounds that contain one. Only maps where at least four of the team's latest five players took part are used.

A habit passes when all of these hold:

1. It appears in at least 50% of rounds.
2. It is seen over at least 3 maps, and on at least 60% of them.
3. The lower end of its 95% interval is above 35%.

Rounds on one map are not independent, so the interval is the wider of a Wilson interval and one that treats each map as a cluster. Habits that fail can still be seen on the plan as hollow markers, but never enter the brief.

## Does the test work?

We found habits on the first 60% of each team's maps, then looked for them on the later 40%. A habit "held" if it still appeared in at least 35% of rounds.

| Group | Held on later maps |
|---|---|
| Passed the test | 284 of 331 (86%) |
| Common, but failed the test | 127 of 194 (65%) |

Habits also weaken: those that passed went from 76% of rounds to 66% on average. The app marks a habit as fading when it is rare on the last two maps.

## First duels and trades

A logistic model predicts whether a lost first duel is traded within 5 seconds, from the distance to the two nearest teammates and to the enemy, the time, and teammate utility just before. Fitted on 2025 and checked on 2026, its predictions are within 2 points of the real rate in each of five groups. The app compares a team's real trade rate with what its spacing predicts, so a team is not blamed for bad luck.

## The round win chance

`etl/board.py` gives both teams a win chance before every round. It is a logistic model of the attackers winning, with four parts:

- **Equipment**, the value of all a team carries when the buy phase ends. One curve serves both teams. It bends at 10k, 20k and 25k credits, because gear on top of a full buy is worth less.
- **Strength**, an Elo rating from earlier maps in the data only. It moves more after a wider win. A new team starts at 1500, and the app says so when a rating rests on fewer than five maps.
- A constant for attacking, and one for pistol rounds, where equipment is left out because both teams have the same money.

We fitted it on Game Changers 2025 (20,001 rounds) and froze it. The two other groups were not used to fit it:

| Rounds, sorted by the chance | GC 2026: said | won | VCT 2025: said | won |
|---|---|---|---|---|
| Lowest fifth | 22% | 26% | 25% | 26% |
| Second | 42% | 42% | 44% | 48% |
| Middle | 51% | 52% | 51% | 50% |
| Fourth | 61% | 59% | 58% | 54% |
| Highest fifth | 81% | 80% | 78% | 78% |

To choose what goes in, we measured the AUC: how often a round the attackers won has a higher chance than one they lost. Pistol rounds and overtime are left out here. Intervals resample whole maps.

| Forecast from | GC 2026 | VCT 2025 |
|---|---|---|
| Equipment alone | 71.5% | 69.6% |
| Adding strength | +1.02 (0.46 to 1.53) | +0.84 (0.24 to 1.52) |
| Then ready ultimates | +0.13 (-0.04 to 0.27) | +0.29 (0.03 to 0.53) |
| Then map score | +0.20 (0.08 to 0.32) | +0.02 (-0.16 to 0.21) |
| Then money left, previous round, its survivors, or Operators | 0.07 or less | 0.08 or less |

Only equipment and strength are in the chance. The board still shows ready ultimates, because coaches plan around them. With equipment and strength equal, one more than the other team went with 1 to 2 more points of win chance. The previous round adds almost nothing once equipment is known: winning it mostly shows up as better gear.

These are associations, not proof of what wins a round. A chance of 76% still means one loss in four.

## The win plan

The plan answers "what should we prepare against this team?" with three points, and says how well each one is proven.

**What we tested first.** We wrote down 28 choices a team makes: 3 about buying, 11 on attack, 2 after the plant, 10 on defence and 2 on either side. Each was read at a fixed moment, from where the players stood and what they had at that moment. We then compared rounds in like situations: same map, equipment, money, ready ultimates, team strength and time. Choices that looked good in Game Changers 2025 were tried again on Game Changers 2026 and VCT 2025 together, with a Holm correction for trying several.

One choice held after the correction, and a second narrowly failed it. Both are about attackers who go to one site at once after the first kill, with three or more players within 30 m of it 5 seconds later:

| On new matches | Rounds won when they went | When they did not | Difference, like for like | In rounds without another kill in those 5 seconds |
|---|---|---|---|---|
| Lost the first player (4v5) | 39% | 30% | +9.6 (5.2 to 14.0) | +5.6 (0.2 to 10.9) |
| Got the first kill (5v4) | 74% | 70% | +5.1 (0.8 to 9.4) | -0.5 (-6.2 to 5.1) |

We call the first medium and the second weak. Only attackers still alive 5 seconds after the kill can be counted at a site, so a death in that window makes the move less likely and the round harder to win. That is why the last column matters: a player down, about half the gap remains. The second one goes away when no other kill follows, and its corrected p-value is just above 0.05. `etl/plan.py` makes this table. The wider study gave +7.4 (2.7 to 12.2) and +6.0 (1.6 to 10.4), with corrected p-values of 0.02 and 0.06. It used about 800 and 350 fewer rounds, since it also needed to know where players stood 10 seconds after the kill. The code for the other 26 choices and for the random plans below is not in this repository.

**Forcing or saving.** After a lost pistol, a force wins 25 points more of that round and 26 points less of the next. Over four rounds the two come out level: -0.07 rounds (-0.32 to 0.18). In later rounds after a loss, with 10k to 20k to spend, it is +0.07 (-0.03 to 0.17). Only rounds where all four are sure to be played count. Otherwise a losing team is seen only when it won enough to stay in the map, which flatters forcing.

**What an opponent keeps doing.** Six team habits are read from up to ten maps, next to what is usual on the same maps and sides in earlier matches: an Operator on attack and on defence, utility in the first 20 seconds on attack and on defence, the time of the plant, and forcing. The plan shows a habit only when it is clearly away from usual. We tried this at every map of every team. A habit that clear was on the same side of usual over the next three maps 75% of the time (3,705 of 4,970 cases, which overlap). Below that come the utility spots that passed the test above. We found no counter to a habit that clearly wins more, so the plan says what to prepare for and calls the gain not proven.

**Your team next to its equals.** The app shows how often your current five did each thing in the circuit and year of its last match. It sets that beside teams within 75 rating points in the same group, or beside all others when fewer than five are that close. It calls a difference only when the 95% interval leaves the other teams' rate out.

**What the plan does not promise.** We built three-point plans for every team from Game Changers 2025 and scored them on later matches. Of 300 random plans, 55% did as well or better. So the app shows no expected gain, and the order of the three points puts what is specific to the opponent first. It is not a forecast.

## An idea we dropped

We expected attackers to win more against a defence that had used up its utility. In even 5v5 rounds after a full buy, we found no effect at any of the six times we tested, so no card says it. The app shows this result.

## The brief

Fixed rules in `etl/cards.py` and `web/src/planRules.ts` write every sentence. The first turns passed habits, Operator use and trade rates into at most five if-then cards, the second writes the win plan. Each card has its count, interval, example rounds and a rule for when to drop it. No language model writes them.

## The public demo

The match data is licensed and cannot be published. `etl/demo.py` invents teams, floor plans and matches from made-up probabilities, with some habits that last, some that fade, a simple economy, and noise. Nothing in it is fitted to or sampled from real matches. The invented rounds enter the same analysis code after the extraction step. The demo shows how the tool works, not evidence that it works; that evidence is the tables above, which come from the official data.

## Limits

- GRID does not record where an ability lands. Markers show where the caster stood and aimed.
- Positions for VCT Americas 2025 are sampled once a second, so they can be a few metres off.
- Cloud9's main team appears only in 2025 matches. Cloud9 GC appears from July to September 2026.
- Place names are the nearest callout point and can be one area off.
- The backtest covers teams whose core stayed together. It does not describe a team after a rebuild.
