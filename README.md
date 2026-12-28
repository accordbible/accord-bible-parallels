# Accord Bible Parallels

Consolidated, audited, trilingual (`Topic_EN`, `Topic_TC`, `Topic_SC`) Bible parallel and chronological harmony datasets with verse-level mapping to the **Accord Bible Translation** (`ABT` / `ABT-TC` / `ABT-SC`) versification, built from `collections3.sqlite` (`PARALLEL` & `PARALLEL_INDEXES`, Tools 0–29) and enriched with curated canonical parallel additions across the Old and New Testaments.

> Companion datasets:
> - **[Accord Bible Infographics](https://github.com/accordbible/accord-bible-infographics)** — 350 trilingual verse-anchored infographics
> - **[Accord Bible Atlas](https://github.com/accordbible/accord-bible-atlas)** — 164 coordinate-verified 4K Bible maps
> - **[Accord Bible Promises](https://github.com/accordbible/accord-bible-promises)** — 157 topical trilingual Bible promises

## Files in This Repo

| File | Rows | Verse Links | Unique Verses | Books | Purpose |
|---|---:|---:|---:|---:|---|
| [`parallels.tsv`](./parallels.tsv) | **868** | 13,346 | 8,653 | 43 | **Master Canonical Parallels** — true multi-passage parallels only (`StreamCount >= 2`), deduplicated across all 30 source tools + canonical additions |
| [`gospel_harmony.tsv`](./gospel_harmony.tsv) | **507** | 5,847 | 3,768 | 5 | **Full 4-Column Chronological Gospel Harmony** — complete Aland-Synopsis sequence (Matthew, Mark, Luke, John, OtherNT), including single-Gospel unique pericopes |
| [`ot_harmony.tsv`](./ot_harmony.tsv) | **709** | 5,551 | 5,320 | 16 | **Full Chronological OT Historical Harmony** — Adam through the Decree of Cyrus (Samuel–Kings, Chronicles, and parallel Pentateuch/Psalms/Prophets/Ezra-Nehemiah intersections) |

## Schemas

### 1. `parallels.tsv`
| Column | Description |
|---|---|
| `ID` | Stable canonical identifier (`PAR0001`–`PAR0868`) |
| `Category` | Canonical corpus group: `Pentateuch & Law` (100), `Historical` (347), `Psalms & Wisdom` (14), `Prophets` (8), `Gospels` (370), `Acts & Epistles` (22), `OT-NT Parallels` (7) |
| `ParallelType` | Structural classification (`Multi-Book`, `Same-Book Doublet`, `4-Gospel`, `Triple-Tradition (Matt-Mark-Luke)`, `Double-Tradition (Matt-Luke)`, `Matt-Mark`, `Mark-Luke`, etc.) |
| `Topic_EN` | Clean English pericope title (numbering prefixes stripped, typos fixed) |
| `Topic_TC` | Idiomatic Traditional Chinese title (和合本 / CUV terminology; official titles harvested from Tools 17–29 where matched) |
| `Topic_SC` | Simplified Chinese title (converted from `Topic_TC` via OpenCC `t2s`) |
| `StreamCount` | Number of parallel passage streams (`>= 2` for every row) |
| `BookCount` | Number of distinct Bible books represented |
| `References` | Side-by-side parallel streams separated by ` \|\| ` (e.g., `Matt 3:13-17 \|\| Mark 1:9-11 \|\| Luke 3:21-22`) |
| `Passages` | Canonical Python list of `(Book, Chapter, Verse)` tuples validated against `refined.tsv` |

### 2. `gospel_harmony.tsv`
| Column | Description |
|---|---|
| `HarmonyOrder` | Chronological sequence number (`1`–`507`) |
| `ID` | Stable identifier (`GH001`–`GH507`) |
| `Era` | Chronological ministry era (`Prologue & Infancy`, `Preparation & Early Ministry`, `Galilean Ministry`, `Later Judean & Perean Ministry`, `Passion Week`, `Resurrection & Ascension`) |
| `ParallelType` | Gospel combination (`4-Gospel`, `Triple-Tradition (Matt-Mark-Luke)`, `Double-Tradition (Matt-Luke)`, `Unique (Matthew)`, `Unique (Mark)`, `Unique (Luke)`, `Unique (John)`, etc.) |
| `Topic_EN`, `Topic_TC`, `Topic_SC` | Trilingual pericope titles |
| `Matthew`, `Mark`, `Luke`, `John`, `OtherNT` | Dedicated per-Gospel passage columns for side-by-side synopsis rendering |
| `References`, `Passages` | ` \|\| `-delimited references and validated `(Book, Chapter, Verse)` tuple list |

### 3. `ot_harmony.tsv`
| Column | Description |
|---|---|
| `HarmonyOrder` | Chronological sequence number (`1`–`709`) |
| `ID` | Stable identifier (`OTH001`–`OTH709`) |
| `Era` | Historical era (`Primeval & Patriarchal Genealogies`, `Samuel & Saul`, `Reign of David`, `Reign of Solomon`, `Divided Kingdom (Israel & Judah)`, `Kingdom of Judah Alone`, `Fall of Jerusalem & Exile Appendix`) |
| `ParallelType` | Stream combination (`Sam/Kgs-Chronicles`, `Sam/Kgs-Chronicles-Other`, `Sam/Kgs-Other`, `Chronicles-Other`, `Unique (Samuel-Kings)`, `Unique (Chronicles)`, `Other OT`) |
| `Topic_EN`, `Topic_TC`, `Topic_SC` | Trilingual pericope titles |
| `Samuel_Kings`, `Chronicles`, `OtherPassages` | Dedicated parallel stream columns for side-by-side OT historical comparison |
| `References`, `Passages` | ` \|\| `-delimited references and validated `(Book, Chapter, Verse)` tuple list |

## Key Data Hygiene Fixes & Canonical Additions

1. **Deduplicated 13 EN↔TC Mirror Tools & Mirror Pairs**:
   - `Tools 17–29` (521 rows) were verified to be 100% verse-for-verse Traditional Chinese mirrors of `Tools 4–16`; their titles were harvested directly into `Topic_TC` without duplicating rows.
   - Mirror-duplicate pairs within `Tool 5` (77 Samuel/Kings-first vs. Chronicles-first pairs) and `Tool 6` (`Ps 14 // Ps 53` and `Ps 40 // Ps 70`) were consolidated.
2. **Recovered 26 Untagged Continuation References Dropped by `PARALLEL_INDEXES`**:
   - Parsed raw `PARALLEL` HTML directly to recover all 26 rows with untagged continuation ranges (e.g., `1Chr 16:8-36 \|\| Ps 105:1-15 \|\| Ps 96:1-13 \|\| Ps 106:1, 47-48`, `2Sam 22 \|\| Ps 18`, `Ps 14 \|\| Ps 53`, and Passion Week Luke/John continuations in `Tool 7`).
3. **Fixed 3 Source Database Bugs**:
   - `Tool 0 #186`: `1Ch 36:35-36` (invalid chapter) → `1Chr 16:35-36`.
   - `Tool 0 #393`: untagged `1King16:5-6` (empty in `PARALLEL_INDEXES`) → `1Kgs 16:5-6`.
   - `Tool 0 #617`: reversed range `2Ch 30:23-22` → `2Chr 30:13-22`.
   - Clamped out-of-range critical-text verse references (`Isa 39:9` → `Isa 39:8`; critical-text omitted NT verses) against canonical `refined.tsv`.
4. **Canonical Parallel Additions (73 Curated Entries)**:
   - **Pentateuch & Law**: Ten Commandments (`Exod 20 // Deut 5`), Annual Feast Calendar, Clean/Unclean Animals (`Lev 11 // Deut 14`), Cities of Refuge, Sabbatical/Jubilee, Tithes, Blessings & Curses (`Lev 26 // Deut 28`), Patriarch's Wife as Sister (`Gen 12 // 20 // 26`).
   - **Historical & Post-Exilic**: Conquest accounts (`Josh 15 // Judg 1`), Levitical Cities (`Josh 21 // 1Chr 6`), Decree of Cyrus (`2Chr 36:22-23 // Ezra 1:1-4`), Returnee Lists (`Ezra 2 // Neh 7`), Jerusalem Residents (`1Chr 9 // Neh 11`), Sennacherib & Hezekiah (`2Kgs 18–20 // 2Chr 32 // Isa 36–39`), Fall of Jerusalem (`2Kgs 24–25 // 2Chr 36 // Jer 39 // Jer 52`).
   - **Psalms & Wisdom**: Internal Psalms doublets (`Ps 14 // 53`, `Ps 31:1-3 // 71:1-3`, `Ps 40:13-17 // 70`, `Ps 57 + 60 // 108`, `Ps 115 // 135`) and Proverbs doublets (`Prov 14:12 // 16:25`, `18:8 // 26:22`, `20:16 // 27:13`, `21:9 // 25:24`, `22:3 // 27:12`).
   - **Prophets**: `Isa 2:2-4 // Mic 4:1-3`, `Jer 49 // Obad 1`, `Isa 15–16 // Jer 48`, `Isa 11:9 // Hab 2:14`, `Jer 10 // Jer 51`, `Ezek 1 // Ezek 10 // Rev 4`, `Dan 7 // Rev 13`.
   - **Acts & Epistles**: Paul's Conversion (`Acts 9 // 22 // 26`), Cornelius (`Acts 10 // 11`), 10 major `Eph // Col` parallel blocks, 5 `2Pet 2–3 // Jude` parallel blocks, `Rom // Gal` parallels, `1Tim 3 // Titus 1` overseer qualifications, `Rom 12 // 1Cor 12 // Eph 4` Body & Gifts.
   - **OT–NT Sustained Parallels**: New Covenant (`Jer 31 // Heb 8, 10`), Outpouring of the Spirit (`Joel 2 // Acts 2`), Suffering Servant (`Isa 53 // Acts 8 // 1Pet 2`), Melchizedek (`Gen 14 // Ps 110 // Heb 7`), Cornerstone (`Ps 118 // Isa 8, 28 // 1Pet 2`), Lord's Supper (`Gospels // 1Cor 11`), New Heavens & Tree of Life (`Gen 2 // Isa 65 // Ezek 47 // 2Pet 3 // Rev 21–22`).

## Audit Verification (100% Pass)

- **0** missing `Topic_EN`, `Topic_TC`, or `Topic_SC` entries across all 2,084 rows.
- **0** invalid `(Book, Chapter, Verse)` tuples across all 24,744 verse links.
- **0** `References` ↔ `Passages` round-trip mismatches.
- **0** per-column stream mismatches in `gospel_harmony.tsv` and `ot_harmony.tsv`.
- **0** single-stream rows in `parallels.tsv` (`100%` have `StreamCount >= 2`).

## Provenance

The build script that produced the three TSVs is included at [`scripts/build_parallels.py`](scripts/build_parallels.py) with its trilingual title dictionary [`scripts/parallels_tc_map.json`](scripts/parallels_tc_map.json).

> **Note:** the script was run against local, non-bundled source databases
> (`collections3.sqlite`, `refined.tsv`, `morphology.sqlite`) and `opencc`.
> Regenerating the datasets therefore requires those sources; the committed
> TSVs are the final, verified outputs.

## Credits

Curated and directed by [Eliran Wong](https://github.com/eliranwong) (黃以樂牧師), assisted by multiple AI models across data consolidation, auditing, trilingual localization, and documentation.

## License

You may freely distribute this edition **digitally** with proper credit and attribution under the license below. For **printed publishing** (or commercial use), please contact [Eliran Wong](https://github.com/eliranwong) at <support@accordbible.org> for permission.

<a href="https://github.com/accordbible/accord-bible-parallels">Accord Bible Parallels</a> © 2027 by <a href="https://accordbible.org">AccordBible.org</a> is licensed under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International</a><img src="https://mirrors.creativecommons.org/presskit/icons/cc.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/by.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/nc.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;"><img src="https://mirrors.creativecommons.org/presskit/icons/sa.svg" alt="" style="max-width: 1em;max-height:1em;margin-left: .2em;">
