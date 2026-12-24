# Methodology

## The question

Before a match, a coach wants to know what the other team does with its utility, and which of those habits is safe to plan around. Counting is easy. The risk is a pattern that looks strong on a few maps and is gone by the next one. YOIMIYA therefore tests each habit before it reaches the brief.

## From events to rounds

`etl/extract.py` streams the GRID event feed and the position supplement of each series and keeps one record per round: lineups, sides, ability casts, kills, plants and buy-phase state. Each cast is placed where its caster stood, using the nearest recorded frame. A position is never interpolated across a gap.

We kept 40,591 rounds on 1,983 valid maps, from 160 teams, between January 16, 2025 and September 3, 2026. Rebuilt scores match GRID's final score on 1,980 of those maps.

**Setups.** Abilities placed before the round are ordinary GRID events in freeze time. The supplement also has 113,918 records marked `in_grid: false`, which look like missing setups. We checked: 113,489 of them fire in the second before freeze time starts and none fire during it. They come from the round reset, so we leave them out.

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

## An idea we dropped

We expected attackers to win more against a defence that had used up its utility. In even 5v5 rounds after a full buy, we found no effect at any of the six times we tested, so no card says it. The app shows this result.

## The brief

Fixed rules in `etl/cards.py` turn passed habits, Operator use and trade rates into at most five if-then cards. Each has its count, interval, example rounds and a rule for when to drop it. No language model writes them.

## The public demo

The match data is licensed and cannot be published. `etl/demo.py` invents teams, floor plans and matches from made-up probabilities, with some habits that last, some that fade, and noise. Nothing in it is fitted to or sampled from real matches. The invented rounds enter the same analysis code after the extraction step. The demo shows how the tool works, not evidence that it works; that evidence is the tables above, which come from the official data.

## Limits

- GRID does not record where an ability lands. Markers show where the caster stood and aimed.
- Positions for VCT Americas 2025 are sampled once a second, so they can be a few metres off.
- Cloud9's main team appears only in 2025 matches. Cloud9 GC appears from July to September 2026.
- Place names are the nearest callout point and can be one area off.
- The backtest covers teams whose core stayed together. It does not describe a team after a rebuild.
