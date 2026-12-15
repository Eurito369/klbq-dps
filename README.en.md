[README.en.md](https://github.com/user-attachments/files/36360369/README.en.md)
# Strinova Weapon DPS / TTK Calculator

[English](README.en.md) | [简体中文](README.md)

Parses weapon wikitext from the Chinese Bilibili Wiki (BWIKI) into structured data, computes **DPS (damage per second)**, **BTK (bullets to kill)** and **TTK (time to kill)** under one consistent model, and outputs an interactive comparison table.

The motivation is simple: in game you cannot see how much real output differs between weapons at the same distance, and no official source provides it. The wiki only lists scattered per-shot damage — nothing combining magazine size, reload time and fire rate. This tool fills that gap.

## Preview

Single-target ranking (10 m, body, DPS within one magazine):

| # | Weapon | Type | Per shot | DPS (mag) | DPS (incl. reload) | TTK (230) |
|---|---|---|---|---|---|---|
| 1 | 自由意志 (Free Will) | Shotgun | 91 | 345 | 240 | 0.585 s |
| 2 | 鸣火 (Ringfire) | Shotgun | 56 | 342 | 160 | 0.696 s |
| 3 | 独舞 (Solo Dance) | Micro SMG | 17 | 315 | 145 | 0.722 s |
| 4 | 幻霜 (Phantom Frost) | Micro SMG | 23 | 313 | 161 | 0.683 s |
| 5 | 夜镰 (Night Scythe) | Micro SMG | 25 | 310 | 162 | 0.750 s |

Full interactive table — all 26 weapons across 5 range tiers: **[open the live page](https://eurito369.github.io/klbq-dps/)**. You can also open `docs/index.html` locally (single file, no dependencies).

*Weapon names above use the in-game Chinese names; the parenthetical English is our own gloss, not an official localization.*

## Data source

- **Raw data**: BWIKI "Strinova" weapon pages, wikitext snapshot, season 26SP5 (2026-09 ~ 12), 26 primary weapons
- **Fetch method**: page source via the MediaWiki API, no manual edits to numbers
- **Snapshot time**: December 2026

In-game behaviour takes precedence; wiki data can lag behind patches — see *Correction policy* below.

## Method

Let per-shot damage be `d`, magazine size `n`, shot interval `iv`, empty-reload time `rl`:

```
DPS (in-mag)     = d × n / (iv × (n − 1))
                   first shot at t = 0, last shot at (n − 1) × iv, no reload
                   measures "how much you can put out in one burst"

DPS (with reload) = d × n / (iv × (n − 1) + rl)
                   adds one empty reload; measures sustained output

BTK              = ceil(effective HP / d)   computed for 230 and 210 HP
TTK              = iv × (BTK − 1)           first hit at t = 0
```

**Why two DPS numbers**: only "with reload" underestimates high fire-rate burst; only "in-mag" overestimates small magazines. Listing both makes "burst" and "sustained" profiles distinguishable.

**Range tiers**:

- Shotguns: 10 / 15 / 20 / 25 / 30 m, total damage assuming all pellets hit, no hit-zone split
- Other weapons: 10 / 20 / 30 / 40 / 50 m, split by limb / head / lower body
- Charge weapons also computed at full charge

## Correction policy

The wiki's "shot interval" field sometimes contradicts "fire rate (RPM)" — usually a page that wasn't updated after a patch. Rule:

> If `60 / RPM` differs from the listed interval by more than 0.012 s, **RPM wins**, and a correction is printed at runtime.

This run triggered 4 corrections, for example:

```
潮音 (Chao Yin)   listed 0.3 s vs 105 RPM → corrected to 0.5714 s
伏闪 (Fushan)     listed 0.153846 s vs 39 RPM → corrected to 1.5385 s
谢幕曲 (Curtain)  listed 0.5 s vs 25 RPM → corrected to 2.4000 s (1.833 s with bolt cycling)
```

Fire rate is read directly by the engine, so it is more trustworthy than a hand-maintained interval field — hence the choice of RPM as baseline.

## Quick start

```bash
# Requires Python 3.8+, no third-party dependencies

# one command: calculate + inject into the page
python src/update.py
```

Or run the steps separately:

```bash
python src/calc_dps.py    # parse + calculate → data/dps_result.json
python src/build_html.py  # inject data → docs/index.html
```

`update.py` runs both in order and stops on the first failure.

**Idempotent**: when nothing actually changed, the HTML file is not rewritten and the "updated at" date is not touched. Running it repeatedly just prints "no changes" — safe to wire into automation without producing empty commits.

View the table: open `docs/index.html` in a browser, or use the live link above.

## Regular update workflow

After a season patch changes weapon values:

1. **Re-fetch the raw data** and overwrite `data/weapons_raw.json`
   (shape: `{weapon_name: {"wt": wikitext}}`)
2. **Run** `python src/update.py`
3. **Commit**: `git add -A && git commit -m "data: update for season XX"`

If only the formula changed and the data source did not, skip step 1.

## Repository layout

```
klbq-dps/
├── src/
│   ├── calc_dps.py          parse + calculate → data/dps_result.json
│   ├── build_html.py        inject results into the page (idempotent)
│   └── update.py            run both in sequence
├── data/
│   ├── weapons_raw.json     raw wikitext snapshot (26 weapons)
│   └── dps_result.json      results (per range × per hit zone)
└── docs/
    └── index.html           interactive table (single file, data inlined, GitHub Pages ready)
```

Data flow:

```
weapons_raw.json → calc_dps.py → dps_result.json → build_html.py → docs/index.html
```

## Known limitations

- **Single-season snapshot** — values change with patches; data is not auto-synced
- **No skill or attachment bonuses** — raw weapon numbers only; character skills, chips and talents are excluded
- **No shields or armor** — BTK uses fixed effective HP; armor types and damage reduction are not modeled
- **Shotguns assume all pellets hit** — real spread causes misses; the table shows a theoretical ceiling
- **First-shot delay, bolt cycling and ADS time** are not modeled in TTK

These are deliberate trade-offs: a simple, verifiable model beats piling on parameters.

## Data source and license

- **Code**: MIT
- **Weapon data**: from BWIKI "Strinova" weapon pages; copyright belongs to the source wiki and the game's developer. This project only reformats and computes, following the source site's terms
- Not affiliated with the game's official team; an unofficial tool
