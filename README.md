# YOIMIYA

**Y**our **O**pponent's **I**ntel, **M**apped **I**nto **Y**our **A**dvantage

A VALORANT utility scout for coaches. It finds where a team places and casts its utility, tests whether each habit lasts, and puts the ones that pass into a short if-then brief.

Built for Sky's The Limit 2026, Category 1 (Tactical Scouting, Utility Placement & Operator Profiler).

## What it does

- **Win plan.** Pick your team and an opponent. The app gives three things to prepare: what this opponent keeps doing, what to do after the first kill, and one rule for forcing. It shows your own numbers next to teams of your strength, and labels how well each point is proven. It promises no win chance, because plans like this did no better than random ones on past matches.
- **Floor plan.** Setups and casts by phase (before the round, 0 to 20 s, 20 to 40 s, later), drawn on plans made from player positions. No Riot artwork.
- **Brief.** At most five if-then cards per map and side, each with its count, interval, example rounds and a rule for when to drop it. Fixed rules write the cards, not a language model.
- **Round board.** For every match on the map, the win chance before each round, from both teams' equipment and their strength before the map. Ready ultimates and the result sit beside it, and the rounds that went most clearly against the chance are listed first for review.
- **First duels.** How often a lost first duel is traded, against what the players' spacing predicts.
- **Utility in hand, and the Operator.** Charges still held by living players by round clock, against the league. Who starts with an Operator, and where it gets kills.
- **Check ourselves.** The same view of your own team, with advice on what to vary.

## Try the demo

Needs Node.js 22.12 or later. No account, key or match data.

```bash
git clone https://github.com/Voltatile/yoimiya.git
cd yoimiya/web
npm install
npm run dev
```

The demo opens with **synthetic data**, and says so at the top of the page. Six invented teams play 90 maps on three invented floor plans. `etl/demo.py` makes up the matches, then the same analysis code that reads real matches finds the habits. No number in the demo is about a real team. The How we know tab, on tested habits, the win plan and the win chance, is the exception: it shows totals measured on the official data, and is labelled that way.

`npm run build` writes a static site to `web/dist` that any web host can serve. To rebuild the demo data, run `pip install -r requirements.txt` and `python -m etl.demo` from the top folder.

## Run it on the official data

Registered hackathon participants can use the [official data](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter). Clone it next to this folder, or set `STL_DATA_DIR`. From the top folder:

```bash
pip install -r requirements.txt
python -m etl.extract          # about 2 minutes on 4 cores; writes .cache/
python -m etl.analyze          # about a minute; writes web/public-grid/data
cd web && npm install && npm run dev:grid
```

This analyses every team in the data. A team gets a page once its current roster has played at least 3 matches on one map: 110 of 160 do. Both output folders are git-ignored, and the site built from them (`npm run build:grid`) must stay private.

Tests: `python -m pytest`, and `cd web && npm test`.

## Method

The short version is below. [METHODOLOGY.md](METHODOLOGY.md) has the full write-up.

| Question | Answer in the data |
|---|---|
| Do we rebuild rounds correctly? | Final scores match GRID's on 1,980 of 1,983 valid maps |
| Do habits last? | 284 of 331 that passed the test (86%) still showed in 35% or more of later rounds, against 127 of 194 (65%) that were common but failed it |
| Are charge counts right? | 95.9% of 242,651 checks match GRID's snapshot at the plant |
| Does the trade model generalise? | Fitted on 2025, it predicts 2026 trade rates within 2 points in each of five groups |
| Is the round win chance right? | Set on Game Changers 2025. In Game Changers 2026 and VCT 2025, rounds sorted into five groups were won within 5 points of what it said |
| Which choices win more rounds? | Of 28 we tested, one held on new matches after correcting for the number tried: attackers who go to a site at once after losing the first player. The same move after getting the first kill is doubtful |
| Is forcing better than saving? | Neither. Over four rounds they come out level |
| Do a team's general habits last? | When clearly away from usual, they were still on the same side of usual over the next three maps in 75% of cases (chance is about half) |
| Is a defence with little utility left easier to beat? | No. We expected it and found nothing at any point of the round, so no card says it |

**The test.** A habit needs at least 50% of rounds, at least 3 maps, at least 60% of those maps, and a 95% interval above 35%. The interval is the wider of Wilson and one that treats each map as one cluster. The backtest finds habits on the first 60% of a team's maps and checks them on the rest. The roster filter uses each team's latest five players, so the backtest describes teams whose core stayed together.

**The win chance.** A logistic model with one curve for equipment and one number for the rating gap, both teams treated alike. Ready ultimates, money, map score, the previous round and Operators are left out, because each adds 0.3 points or less to how well it ranks rounds.

**The win plan.** It opens with what the opponent keeps doing (it repeats, gain not proven), then the move to one site (medium evidence a player down, weak a player up), then forcing (neutral). The move counts only attackers still alive 5 seconds after the kill, so deaths can inflate it. `etl/plan.py` recomputes the numbers behind the labels, and a test fails if they stop fitting.

**Buy-phase setups.** GRID records these as ordinary ability events during freeze time. The supplement's `in_grid: false` records look like missing setups but are not: 113,489 of 113,918 fire in the second before freeze time starts, none fire during it, and most are smokes and recon. We leave them out.

**Limits**

- GRID does not record landing points, so markers show where the caster stood and aimed.
- VCT Americas 2025 positions are sampled once a second. The app says so where it matters.
- Cloud9's main team appears only in 2025 matches. Cloud9 GC appears from July to September 2026.
- Place names are the nearest callout point, so they can be one area off.
- The win chance describes how rounds like this one usually go. It is for reviewing a match, not for calls during one, and it does not say why a round was won.
- Going to a site at once goes with more round wins, but we cannot show that the move alone causes them.
- Charges that refill mid-round are not seen until the next snapshot.

## Built with JetBrains tools

Junie CLI, JetBrains' coding agent, made the changes for tab state in shared links, agent and plant-site counts in Stats, phone map readability, card and map clock rounding, flash advice wording, the manual GitHub Pages workflow, and this follow-up. Claude Code wrote most of the earlier code and reviewed Junie's changes. The sessions are listed in [docs/junie.md](docs/junie.md).

## Data and third parties

- **Match data** is proprietary to GRID and is not in this repository, nor is the bundle built from it. `etl/findings.json` holds league-wide totals only. `tests/test_no_leak.py` fails if raw data files are added, or if the published bundle is anything but the invented one. Match data by GRID, © GRID eSports GmbH and Riot Games, Inc. Supplements © 2026 Cloud9 Esports, Inc.
- **Callouts** in `etl/callouts.csv` (names and coordinates) come from [valorant-api.com](https://valorant-api.com), an unofficial community API. Only the official-data path uses them. Site positions are measured from plants.
- **Font**: Barlow and Barlow Condensed, SIL Open Font License, loaded from Google Fonts.
- **Artwork**: none from Riot Games, GRID, Cloud9 or any player. Agent and ability names are used only to say what was cast.

YOIMIYA isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.

Code is [MIT](LICENSE).
