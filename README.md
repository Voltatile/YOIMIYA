# YOIMIYA

**Y**our **O**pponent's **I**ntel, **M**apped **I**nto **Y**our **A**dvantage

A VALORANT utility scout for coaches. It finds where a team places and casts its utility, tests whether each habit lasts, and puts only the ones that pass into a short if-then brief.

Built for Sky's The Limit 2026, Category 1 (Utility Placement & Ability Analysis).

## What it does

- **Floor plan.** Setups and casts by phase (before the round, 0 to 20 s, 20 to 40 s, later), drawn on plans made from player positions. No Riot artwork.
- **Brief.** At most five if-then cards per map and side, each with its count, interval, example rounds and a rule for when to drop it. Fixed rules write the cards, not a language model.
- **First duels.** How often a lost first duel is traded, against what the players' spacing predicts.
- **Utility in hand, and the Operator.** Charges still held by living players by round clock, against the league. Who starts with an Operator, and where it gets kills.
- **Check ourselves.** The same view of your own team, with advice on what to vary.

## Run it

Clone the [official data](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) next to this folder, or set `STL_DATA_DIR`.

```bash
pip install -r requirements.txt
python -m etl.extract          # about 2 minutes on 4 cores; writes .cache/ (git-ignored)
python -m etl.analyze          # about 20 seconds; writes web/public/data
cd web && npm install && npm run dev
```

`python -m etl.analyze --all` builds every team into `.cache/full-data`. Tests: `python -m pytest` and `cd web && npm test`.

## Method

| Question | Answer in the data |
|---|---|
| Do we rebuild rounds correctly? | Final scores match GRID's on 1,980 of 1,983 valid maps |
| Do habits last? | 284 of 331 that passed the test (86%) still showed in 35% or more of later rounds, against 127 of 194 (65%) that were common but failed it |
| Are charge counts right? | 95.9% of 242,651 checks match GRID's snapshot at the plant |
| Does the trade model generalise? | Fitted on 2025, it predicts 2026 trade rates within 2 points in each of five groups |
| Is a defence with little utility left easier to beat? | No. We expected it and found nothing at any point of the round, so no card says it |

**The test.** A habit needs at least 50% of rounds, at least 3 maps, at least 60% of those maps, and a 95% interval above 35%. The interval is the wider of Wilson and one that treats each map as one cluster. The backtest finds habits on the first 60% of a team's maps and checks them on the rest. The roster filter uses each team's latest five players, so the backtest describes teams whose core stayed together.

**Buy-phase setups.** GRID records these as ordinary ability events during freeze time. The supplement's `in_grid: false` records look like missing setups but are not: 113,489 of 113,918 fire in the second before freeze time starts, none fire during it, and most are smokes and recon. We leave them out.

**Limits**

- GRID does not record landing points, so markers show where the caster stood and aimed.
- VCT Americas 2025 positions are sampled once a second. The app says so where it matters.
- Cloud9's main team appears only in 2025 matches. Cloud9 GC appears from July to September 2026.
- Place names are the nearest callout point, so they can be one area off.
- Charges that refill mid-round are not seen until the next snapshot.

## Data licence

The match data is proprietary and is not in this repository. Neither is the bundle built from it: `web/public/data` is git-ignored, so run the two pipeline steps above before you open the app. That bundle holds aggregates plus up to six example rounds per habit, for 14 teams. `tests/test_no_leak.py` fails if raw data files or GRID record IDs appear among the project files.

Callout names and coordinates in `etl/callouts.csv` come from valorant-api.com. Site positions are measured from plants.

Match data by GRID, © GRID eSports GmbH and Riot Games, Inc. Supplements © 2026 Cloud9 Esports, Inc. Not endorsed by Riot Games. Code is MIT.
