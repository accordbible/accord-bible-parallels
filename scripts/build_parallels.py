#!/usr/bin/env python3
"""
Build three consolidated, audited, trilingual Bible parallel & harmony datasets
in /home/eliran/dev/biblematedata-data-custom/parallels/:

  1. parallels.tsv       — Master Canonical Bible Parallels (true multi-passage parallels only)
  2. gospel_harmony.tsv  — Full 4-Column Chronological Gospel Harmony (Aland Synopsis backbone)
  3. ot_harmony.tsv      — Full Chronological OT Historical Harmony (Samuel-Kings-Chronicles+)

Sources:
  - /home/eliran/accordbible/data/collections3.sqlite (read-only: PARALLEL & PARALLEL_INDEXES)
  - /home/eliran/dev/LXX-Rahlfs-1935/28_Refine_Translation_HebrewOT_GreekNT_Gemini/outputs/refined.tsv
  - Curated canonical parallel additions (Law, Historical, Psalms/Wisdom, Prophets, Acts, Epistles, OT-NT)
  - Trilingual Topic_EN / Topic_TC / Topic_SC dictionary (scripts/parallels_tc_map.json + OpenCC t2s)
"""

import ast
import csv
import json
import os
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

import opencc

WORKSPACE = Path("/home/eliran/dev/biblematedata-data-custom")
SQLITE_PATH = Path("/home/eliran/accordbible/data/collections3.sqlite")
REFINED_TSV = Path(
    "/home/eliran/dev/LXX-Rahlfs-1935/28_Refine_Translation_HebrewOT_GreekNT_Gemini/outputs/refined.tsv"
)
OUT_DIR = WORKSPACE / "parallels"
TC_MAP_PATH = WORKSPACE / "scripts" / "parallels_tc_map.json"

BOOK_ABBR = {
    1: "Gen", 2: "Exod", 3: "Lev", 4: "Num", 5: "Deut",
    6: "Josh", 7: "Judg", 8: "Ruth", 9: "1Sam", 10: "2Sam",
    11: "1Kgs", 12: "2Kgs", 13: "1Chr", 14: "2Chr", 15: "Ezra",
    16: "Neh", 17: "Esth", 18: "Job", 19: "Ps", 20: "Prov",
    21: "Eccl", 22: "Song", 23: "Isa", 24: "Jer", 25: "Lam",
    26: "Ezek", 27: "Dan", 28: "Hos", 29: "Joel", 30: "Amos",
    31: "Obad", 32: "Jonah", 33: "Mic", 34: "Nah", 35: "Hab",
    36: "Zeph", 37: "Hag", 38: "Zech", 39: "Mal",
    40: "Matt", 41: "Mark", 42: "Luke", 43: "John", 44: "Acts",
    45: "Rom", 46: "1Cor", 47: "2Cor", 48: "Gal", 49: "Eph",
    50: "Phil", 51: "Col", 52: "1Thess", 53: "2Thess", 54: "1Tim",
    55: "2Tim", 56: "Titus", 57: "Phlm", 58: "Heb", 59: "Jas",
    60: "1Pet", 61: "2Pet", 62: "1John", 63: "2John", 64: "3John",
    65: "Jude", 66: "Rev",
}
ABBR_TO_BOOK = {v: k for k, v in BOOK_ABBR.items()}
ABBR_TO_BOOK.update({
    "1Ch": 13, "2Ch": 14, "1King": 11, "1Kings": 11, "2Kings": 12,
    "Mat": 40, "Mar": 41, "Luk": 42, "Joh": 43, "Psa": 19,
    "詩": 19, "創": 1, "出": 2, "利": 3, "民": 4, "申": 5,
})


def load_valid_bcvs():
    valid = set()
    by_book_ch = defaultdict(list)
    with open(REFINED_TSV, "r", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        for row in r:
            b, c, v = int(row[0]), int(row[1]), int(row[2])
            valid.add((b, c, v))
            by_book_ch[(b, c)].append(v)
    max_v = {k: max(vs) for k, vs in by_book_ch.items()}
    return valid, max_v


VALID_BCVS, MAX_VERSE = load_valid_bcvs()
T2S = opencc.OpenCC("t2s")


def expand_span(b, c1, v1, c2, v2):
    """Expand (b, c1, v1) .. (b, c2, v2) into sorted valid BCV tuples."""
    out = []
    for c in range(c1, c2 + 1):
        mv = MAX_VERSE.get((b, c))
        if mv is None:
            continue
        start = v1 if c == c1 else 1
        end = min(v2, mv) if c == c2 else mv
        for v in range(start, end + 1):
            if (b, c, v) in VALID_BCVS:
                out.append((b, c, v))
    return out


def format_bcvs_compact(bcvs):
    """Format a list of BCV tuples (preserving order/grouping by book-chapter runs) into compact ref string."""
    if not bcvs:
        return ""
    # Deduplicate preserving order while grouping contiguous runs within same book
    seen = set()
    ordered = []
    for x in bcvs:
        if x not in seen:
            seen.add(x)
            ordered.append(x)
    # Group contiguous runs (within the same book, allowing skipped critical-text verses if consecutive in VALID_BCVS)
    # Build ordered index of VALID_BCVS per book
    parts = []
    i = 0
    while i < len(ordered):
        b, c1, v1 = ordered[i]
        c2, v2 = c1, v1
        j = i + 1
        while j < len(ordered) and ordered[j][0] == b:
            nb, nc, nv = ordered[j]
            # Check if (nb, nc, nv) is the very next valid verse after (b, c2, v2)
            if nc == c2:
                # check no valid verse between v2 and nv
                between = [v for v in range(v2 + 1, nv) if (b, nc, v) in VALID_BCVS]
                if not between and nv > v2:
                    c2, v2 = nc, nv
                    j += 1
                    continue
            elif nc == c2 + 1 and nv == 1 and v2 == MAX_VERSE.get((b, c2)):
                c2, v2 = nc, nv
                j += 1
                continue
            break
        abbr = BOOK_ABBR[b]
        if c1 == c2:
            if v1 == v2:
                parts.append(f"{abbr} {c1}:{v1}")
            else:
                parts.append(f"{abbr} {c1}:{v1}-{v2}")
        else:
            parts.append(f"{abbr} {c1}:{v1}-{c2}:{v2}")
        i = j
    return "; ".join(parts)


def parse_ref_string(ref_str):
    """Parse a clean reference string like 'Gen 5:1-32' or 'Luke 22:7-13; 22:21-23' into BCV tuples."""
    bcvs = []
    cur_b = None
    cur_c = None
    for part in re.split(r"[;；]", ref_str):
        part = part.strip()
        if not part:
            continue
        # Match optional book name
        m = re.match(r"^([1-3]?[A-Za-z]+)\s+(.+)$", part)
        if m and m.group(1) in ABBR_TO_BOOK:
            cur_b = ABBR_TO_BOOK[m.group(1)]
            rest = m.group(2).strip()
        else:
            rest = part
        for sub in rest.split(","):
            sub = sub.strip()
            if not sub:
                continue
            # c1:v1-c2:v2
            m1 = re.match(r"^(\d+):(\d+)\s*-\s*(\d+):(\d+)$", sub)
            if m1:
                c1, v1, c2, v2 = map(int, m1.groups())
                cur_c = c2
                bcvs.extend(expand_span(cur_b, c1, v1, c2, v2))
                continue
            # c1:v1-v2
            m2 = re.match(r"^(\d+):(\d+)\s*-\s*(\d+)$", sub)
            if m2:
                c1, v1, v2 = map(int, m2.groups())
                cur_c = c1
                bcvs.extend(expand_span(cur_b, c1, v1, c1, v2))
                continue
            # c1:v1
            m3 = re.match(r"^(\d+):(\d+)$", sub)
            if m3:
                c1, v1 = map(int, m3.groups())
                cur_c = c1
                bcvs.extend(expand_span(cur_b, c1, v1, c1, v1))
                continue
            # v1-v2 (same chapter)
            m4 = re.match(r"^(\d+)\s*-\s*(\d+)$", sub)
            if m4 and cur_c is not None:
                v1, v2 = map(int, m4.groups())
                bcvs.extend(expand_span(cur_b, cur_c, v1, cur_c, v2))
                continue
            # whole chapter c1 (only if no cur_c or whole chapter explicitly intended)
            m5 = re.match(r"^(\d+)$", sub)
            if m5:
                n = int(m5.group(1))
                if cur_c is not None and (cur_b, cur_c, n) in VALID_BCVS and ":" in rest:
                    bcvs.extend(expand_span(cur_b, cur_c, n, cur_c, n))
                else:
                    cur_c = n
                    mv = MAX_VERSE.get((cur_b, n), 1)
                    bcvs.extend(expand_span(cur_b, n, 1, n, mv))
                continue
            raise ValueError(f"Unparsed ref token {sub!r} in {ref_str!r}")
    return bcvs


def parse_parallel_html(tool, num, html_str):
    """
    Parse a PARALLEL.Passages HTML string into a list of parallel streams,
    where each stream is a list of valid BCV tuples (one per distinct parallel slot).
    Recovers all 26 untagged continuation refs and fixes known DB typos.
    """
    if not html_str or not html_str.strip():
        return []

    # Fix known source DB typos
    if tool == 0 and num == 186:
        html_str = html_str.replace("bcv(13,36,35,36,36)", "bcv(13,16,35,16,36)")
    if tool == 0 and num == 393:
        return [expand_span(11, 16, 5, 16, 6)]
    if tool == 0 and num == 617:
        html_str = html_str.replace("bcv(14,30,23,30,22)", "bcv(14,30,13,30,22)")

    # Tokenize into <ref ...>...</ref> and untagged text chunks
    tokens = re.split(r"(<ref\s+onclick=\"bcv\([^)]+\)\">.*?</ref>)", html_str)
    streams = []  # list of (book, [bcv...])
    last_b = None
    last_c = None

    for tok in tokens:
        tok_s = tok.strip()
        if not tok_s:
            continue
        m_ref = re.match(r'<ref\s+onclick="bcv\(([^)]+)\)">(.*?)</ref>', tok_s)
        if m_ref:
            nums = [int(x.strip()) for x in m_ref.group(1).split(",")]
            if len(nums) == 3:
                b, c1, v1 = nums
                c2, v2 = c1, v1
            elif len(nums) == 5:
                b, c1, v1, c2, v2 = nums
            else:
                continue
            bcvs = expand_span(b, c1, v1, c2, v2)
            last_b, last_c = b, c2
            if bcvs:
                streams.append([b, bcvs])
        else:
            # Check for untagged refs like "；詩53", "；16:1-17", "，63-71", "；15:25-16:6，43"
            cleaned = re.sub(r"^[\s;；,，\.]+|[\s;；,，\.]+$", "", tok_s)
            if not cleaned:
                continue
            for seg in re.split(r"[;；,，]", cleaned):
                seg = seg.strip()
                if not seg:
                    continue
                # Explicit Chinese book + chapter e.g. 詩53, 詩18, 詩14, 詩70
                m_zh = re.match(r"^(詩)\s*(\d+)$", seg)
                if m_zh:
                    b = 19
                    c = int(m_zh.group(2))
                    mv = MAX_VERSE.get((b, c), 1)
                    bcvs = expand_span(b, c, 1, c, mv)
                    last_b, last_c = b, c
                    if bcvs:
                        streams.append([b, bcvs])
                    continue
                # Continuation in last_b
                if last_b is None:
                    continue
                bcvs = []
                m1 = re.match(r"^(\d+):(\d+)\s*-\s*(\d+):(\d+)$", seg)
                m2 = re.match(r"^(\d+):(\d+)\s*-\s*(\d+)$", seg)
                m3 = re.match(r"^(\d+):(\d+)$", seg)
                m4 = re.match(r"^(\d+)\s*-\s*(\d+)$", seg)
                m5 = re.match(r"^(\d+)$", seg)
                if m1:
                    c1, v1, c2, v2 = map(int, m1.groups())
                    bcvs = expand_span(last_b, c1, v1, c2, v2)
                    last_c = c2
                elif m2:
                    c1, v1, v2 = map(int, m2.groups())
                    bcvs = expand_span(last_b, c1, v1, c1, v2)
                    last_c = c1
                elif m3:
                    c1, v1 = map(int, m3.groups())
                    bcvs = expand_span(last_b, c1, v1, c1, v1)
                    last_c = c1
                elif m4 and last_c is not None:
                    v1, v2 = map(int, m4.groups())
                    bcvs = expand_span(last_b, last_c, v1, last_c, v2)
                elif m5 and last_c is not None:
                    v1 = int(m5.group(1))
                    bcvs = expand_span(last_b, last_c, v1, last_c, v1)
                if bcvs:
                    # Attach continuation to the previous stream if same book
                    if streams and streams[-1][0] == last_b:
                        streams[-1][1].extend(bcvs)
                    else:
                        streams.append([last_b, bcvs])

    # Merge adjacent or same-book streams ONLY when they belong to the same book in a multi-book parallel;
    # keep same-book distinct streams separate when it is a same-book doublet (e.g., Ps 14 // Ps 53 or Gen 12 // Gen 20).
    all_books = {b for b, _ in streams}
    if len(all_books) > 1:
        merged = []
        by_b = {}
        for b, bcvs in streams:
            if b in by_b:
                by_b[b].extend(bcvs)
            else:
                by_b[b] = list(bcvs)
                merged.append(b)
        result = []
        for b in merged:
            # deduplicate preserving order
            seen = set()
            dedup = [x for x in by_b[b] if not (x in seen or seen.add(x))]
            result.append(dedup)
        return result
    else:
        # Single-book: keep separate streams if they are in different chapters or non-overlapping pericopes
        result = []
        for _, bcvs in streams:
            seen = set()
            dedup = [x for x in bcvs if not (x in seen or seen.add(x))]
            if dedup:
                result.append(dedup)
        return result


def clean_topic_en(text):
    """Strip leading numbering prefixes ('1. ', '387. ', '1: ') and fix known typos."""
    s = (text or "").strip()
    s = re.sub(r"^\d+[\.:]\s*", "", s)
    s = s.replace("Jepheth’s", "Japheth’s").replace("Jepheth's", "Japheth's")
    s = s.replace("annunication", "annunciation")
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_topic_tc(text):
    s = (text or "").strip()
    s = re.sub(r"^\d+[\.:、]\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def streams_to_refs_and_passages(streams):
    """Convert list of streams (each a list of BCV tuples) into (' || '-joined refs, deduped sorted/ordered BCV list)."""
    ref_parts = []
    all_bcvs = []
    seen = set()
    for st in streams:
        r = format_bcvs_compact(st)
        if r:
            ref_parts.append(r)
        for x in st:
            if x not in seen:
                seen.add(x)
                all_bcvs.append(x)
    return " || ".join(ref_parts), all_bcvs


def jaccard(s1, s2):
    if not s1 or not s2:
        return 0.0
    return len(s1 & s2) / len(s1 | s2)


def overlap_min(s1, s2):
    if not s1 or not s2:
        return 0.0
    return len(s1 & s2) / min(len(s1), len(s2))


# ---------------------------------------------------------------------------
# Curated Canonical Parallel Additions (missing or under-covered in collections3.sqlite)
# Format: (Category, ParallelType, Topic_EN, Topic_TC, [stream_ref_1, stream_ref_2, ...])
# ---------------------------------------------------------------------------
CANONICAL_ADDITIONS = [
    # --- Law & Covenant (Pentateuch) ---
    ("Pentateuch & Law", "Multi-Book", "The Ten Commandments", "十誡",
     ["Exod 20:1-17", "Deut 5:6-21"]),
    ("Pentateuch & Law", "Multi-Book", "The Annual Feast Calendar", "年度節期條例",
     ["Exod 23:14-17", "Exod 34:18-23", "Lev 23:1-44", "Num 28:1-29:40", "Deut 16:1-17"]),
    ("Pentateuch & Law", "Multi-Book", "Clean and Unclean Animals", "潔淨與不潔淨的動物",
     ["Lev 11:1-47", "Deut 14:3-21"]),
    ("Pentateuch & Law", "Multi-Book", "Cities of Refuge", "逃城條例",
     ["Exod 21:12-14", "Num 35:9-34", "Deut 19:1-13", "Josh 20:1-9"]),
    ("Pentateuch & Law", "Multi-Book", "Laws on Hebrew Servants and Release", "希伯來僕人與釋放條例",
     ["Exod 21:1-11", "Lev 25:39-55", "Deut 15:12-18"]),
    ("Pentateuch & Law", "Multi-Book", "Sabbatical Year and Year of Jubilee", "安息年與禧年",
     ["Exod 23:10-11", "Lev 25:1-24", "Deut 15:1-11"]),
    ("Pentateuch & Law", "Multi-Book", "Laws on Tithes and Firstfruits", "什一奉獻與初熟果子條例",
     ["Lev 27:30-33", "Num 18:21-32", "Deut 14:22-29", "Deut 26:1-15"]),
    ("Pentateuch & Law", "Multi-Book", "Blessings for Obedience and Curses for Disobedience", "順服的福分與悖逆的咒詛",
     ["Lev 26:1-46", "Deut 28:1-68"]),
    ("Pentateuch & Law", "Multi-Book", "Prohibition Against Idolatry and Pagan Practices", "禁止偶像崇拜與異教習俗",
     ["Exod 23:23-33", "Lev 18:1-30", "Deut 7:1-6", "Deut 12:29-32", "Deut 18:9-14"]),
    ("Pentateuch & Law", "Multi-Book", "Impartial Justice and Care for the Vulnerable", "公正審判與關懷弱勢群體",
     ["Exod 22:21-27", "Exod 23:1-9", "Lev 19:15-18", "Deut 16:18-20", "Deut 24:17-22"]),
    ("Pentateuch & Law", "Multi-Book", "Water from the Rock", "磐石出水",
     ["Exod 17:1-7", "Num 20:1-13"]),
    ("Pentateuch & Law", "Multi-Book", "Quail and Manna in the Wilderness", "曠野的嗎哪與鵪鶉",
     ["Exod 16:1-36", "Num 11:4-34"]),
    ("Pentateuch & Law", "Multi-Book", "Appointment of Elders and Judges", "設立長老與審判官",
     ["Exod 18:13-27", "Num 11:16-25", "Deut 1:9-18"]),
    ("Pentateuch & Law", "Multi-Book", "Sending the Twelve Spies into Canaan", "打發十二探子窺探迦南",
     ["Num 13:1-14:45", "Deut 1:19-46"]),
    ("Pentateuch & Law", "Multi-Book", "Defeat of Sihon and Og", "擊敗西宏與噩",
     ["Num 21:21-35", "Deut 2:26-3:11"]),
    ("Pentateuch & Law", "Same-Book Doublet", "The Patriarch's Wife Presented as Sister", "族長稱妻為妹",
     ["Gen 12:10-20", "Gen 20:1-18", "Gen 26:6-11"]),

    # --- Historical & Post-Exilic ---
    ("Historical", "Multi-Book", "Conquest of Southern and Central Canaan", "攻取迦南各地記載",
     ["Josh 15:13-19", "Josh 15:63", "Judg 1:1-21"]),
    ("Historical", "Multi-Book", "Cities Assigned to the Levites", "分給利未人的城邑",
     ["Josh 21:1-42", "1Chr 6:54-81"]),
    ("Historical", "Multi-Book", "The Decree of Cyrus Permitting Return from Exile", "古列王准許被擄歸回的詔書",
     ["2Chr 36:22-23", "Ezra 1:1-4"]),
    ("Historical", "Multi-Book", "List of Exiles Returning with Zerubbabel", "隨所羅巴伯歸回的被擄名單",
     ["Ezra 2:1-70", "Neh 7:6-73"]),
    ("Historical", "Multi-Book", "Inhabitants of Jerusalem After the Exile", "被擄歸回後居住耶路撒冷的名單",
     ["1Chr 9:2-34", "Neh 11:3-36"]),
    ("Historical", "Multi-Book", "Sennacherib's Invasion and Deliverance of Jerusalem", "西拿基立入侵與耶路撒冷蒙拯救",
     ["2Kgs 18:13-19:37", "2Chr 32:1-23", "Isa 36:1-37:38"]),
    ("Historical", "Multi-Book", "Hezekiah's Illness, Recovery, and Babylonian Envoys", "希西家患病蒙醫與巴比倫使者來訪",
     ["2Kgs 20:1-21", "2Chr 32:24-33", "Isa 38:1-39:8"]),
    ("Historical", "Multi-Book", "The Fall of Jerusalem and Exile to Babylon", "耶路撒冷淪陷與被擄巴比倫",
     ["2Kgs 24:18-25:30", "2Chr 36:11-21", "Jer 39:1-10", "Jer 52:1-34"]),

    # --- Psalms & Wisdom ---
    ("Psalms & Wisdom", "Same-Book Doublet", "The Fool Says in His Heart, There Is No God", "愚頑人心裡說沒有神",
     ["Ps 14:1-7", "Ps 53:1-6"]),
    ("Psalms & Wisdom", "Multi-Book", "David's Song of Deliverance", "大衛蒙拯救的感恩之歌",
     ["2Sam 22:1-51", "Ps 18:1-50"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "Urgent Prayer for Deliverance", "求神速速搭救的禱告",
     ["Ps 40:13-17", "Ps 70:1-5"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "Steadfast Heart and Victory Through God", "心裡堅定與靠神得勝",
     ["Ps 57:7-11", "Ps 60:5-12", "Ps 108:1-13"]),
    ("Psalms & Wisdom", "Multi-Book", "David's Psalm of Thanksgiving Before the Ark", "大衛在約櫃前的稱謝詩",
     ["1Chr 16:8-36", "Ps 105:1-15", "Ps 96:1-13", "Ps 106:1", "Ps 106:47-48"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "In You, O LORD, I Take Refuge", "耶和華啊，我投靠你",
     ["Ps 31:1-3", "Ps 71:1-3"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "The Folly of Lifeless Idols", "無生命偶像的虛妄",
     ["Ps 115:4-8", "Ps 135:15-18"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "A Way That Seems Right Ends in Death", "人以為正的路至終成為死亡之路",
     ["Prov 14:12", "Prov 16:25"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "The Words of a Whisperer Are Like Choice Morsels", "傳舌人的言語如同美食",
     ["Prov 18:8", "Prov 26:22"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "Take the Garment of One Who Pledges for a Stranger", "為生人作保的就拿他的衣服",
     ["Prov 20:16", "Prov 27:13"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "Better to Live on a Corner of the Housetop", "寧可住在房頂的角上",
     ["Prov 21:9", "Prov 25:24"]),
    ("Psalms & Wisdom", "Same-Book Doublet", "The Prudent Sees Danger and Hides", "通達人見禍藏躲",
     ["Prov 22:3", "Prov 27:12"]),

    # --- Prophets ---
    ("Prophets", "Multi-Book", "The Mountain of the LORD and Swords into Plowshares", "耶和華殿的山與將刀打成犁頭",
     ["Isa 2:2-4", "Mic 4:1-3"]),
    ("Prophets", "Multi-Book", "Oracle Against Edom", "論以東的默示",
     ["Jer 49:7-22", "Obad 1:1-9"]),
    ("Prophets", "Multi-Book", "Oracle Against Moab", "論摩押的默示",
     ["Isa 15:1-16:14", "Jer 48:1-47"]),
    ("Prophets", "Multi-Book", "The Earth Filled with the Knowledge of the LORD", "認識耶和華的知識充滿遍地",
     ["Isa 11:9", "Hab 2:14"]),
    ("Prophets", "Same-Book Doublet", "The Creator Contrasted with Worthless Idols", "創造主與虛妄偶像的對比",
     ["Jer 10:12-16", "Jer 51:15-19"]),
    ("Prophets", "Same-Book Doublet", "A People Coming from the North", "從北方而來的民",
     ["Jer 6:22-24", "Jer 50:41-43"]),
    ("Prophets", "Multi-Book", "Vision of the Heavenly Throne and Living Creatures", "天上寶座與活物的異象",
     ["Ezek 1:4-28", "Ezek 10:1-22", "Rev 4:1-11"]),
    ("Prophets", "Multi-Book", "Beasts Rising from the Sea", "從海中上來的獸",
     ["Dan 7:1-8", "Rev 13:1-8"]),

    # --- Acts Internal Parallels ---
    ("Acts & Epistles", "Same-Book Doublet", "Paul's Conversion on the Road to Damascus", "保羅在大馬士革路上的歸主",
     ["Acts 9:1-19", "Acts 22:3-16", "Acts 26:9-18"]),
    ("Acts & Epistles", "Same-Book Doublet", "Peter's Vision and the Conversion of Cornelius", "彼得的異象與哥尼流歸主",
     ["Acts 10:1-48", "Acts 11:1-18"]),

    # --- Epistles: Ephesians // Colossians ---
    ("Acts & Epistles", "Multi-Book", "Greeting and Thanksgiving for Faith and Love (Eph // Col)", "問安與為信心愛心感恩（弗∥西）",
     ["Eph 1:1-2", "Eph 1:15-17", "Col 1:1-4", "Col 1:9"]),
    ("Acts & Epistles", "Multi-Book", "Redemption, Forgiveness, and Supremacy of Christ (Eph // Col)", "基督裡的救贖、赦罪與至高主權（弗∥西）",
     ["Eph 1:7", "Eph 1:20-23", "Col 1:14-20"]),
    ("Acts & Epistles", "Multi-Book", "Reconciliation and Making Peace Through the Cross (Eph // Col)", "藉十字架成就和睦與和好（弗∥西）",
     ["Eph 2:1-16", "Col 1:21-22", "Col 2:13-14"]),
    ("Acts & Epistles", "Multi-Book", "Paul's Stewardship of the Mystery of Christ (Eph // Col)", "保羅作基督奧祕的管家（弗∥西）",
     ["Eph 3:1-9", "Col 1:24-27"]),
    ("Acts & Epistles", "Multi-Book", "Christ the Head and the Growth of the Body (Eph // Col)", "基督為頭與身體的長大（弗∥西）",
     ["Eph 4:15-16", "Col 2:19"]),
    ("Acts & Epistles", "Multi-Book", "Put Off the Old Self and Put On the New Self (Eph // Col)", "脫去舊人、穿上新人（弗∥西）",
     ["Eph 4:22-32", "Col 3:5-14"]),
    ("Acts & Epistles", "Multi-Book", "Walking Wisely and Singing Psalms, Hymns, and Spiritual Songs (Eph // Col)", "智慧行事與詩章頌詞靈歌（弗∥西）",
     ["Eph 5:15-20", "Col 3:16-17", "Col 4:5"]),
    ("Acts & Epistles", "Multi-Book", "Christian Household Code: Wives, Husbands, Children, Parents, Slaves, Masters (Eph // Col)", "基督徒家庭倫理：夫妻、親子、主僕（弗∥西）",
     ["Eph 5:22-6:9", "Col 3:18-4:1"]),
    ("Acts & Epistles", "Multi-Book", "Steadfast Prayer and Open Doors for the Gospel (Eph // Col)", "恆切禱告與為福音開傳道的門（弗∥西）",
     ["Eph 6:18-20", "Col 4:2-4"]),
    ("Acts & Epistles", "Multi-Book", "Commendation of Tychicus (Eph // Col)", "推薦推基古（弗∥西）",
     ["Eph 6:21-22", "Col 4:7-8"]),

    # --- Epistles: 2 Peter // Jude ---
    ("Acts & Epistles", "Multi-Book", "Warning Against False Teachers Who Deny the Master (2Pet // Jude)", "警戒不認主的假師傅（彼後∥猶）",
     ["2Pet 2:1-3", "Jude 1:4"]),
    ("Acts & Epistles", "Multi-Book", "Judgment on Fallen Angels and Sodom and Gomorrah (2Pet // Jude)", "犯罪天使與所多瑪蛾摩拉的審判（彼後∥猶）",
     ["2Pet 2:4-10", "Jude 1:5-8"]),
    ("Acts & Epistles", "Multi-Book", "Reckless Reviling of Glorious Ones and the Way of Balaam (2Pet // Jude)", "毀謗尊榮者與巴蘭的道路（彼後∥猶）",
     ["2Pet 2:10-16", "Jude 1:8-11"]),
    ("Acts & Epistles", "Multi-Book", "Waterless Springs, Driven Clouds, and Arrogant Boasts (2Pet // Jude)", "無水的井、狂風催逼的霧氣與誇大的話（彼後∥猶）",
     ["2Pet 2:17-18", "Jude 1:12-16"]),
    ("Acts & Epistles", "Multi-Book", "Scoffers in the Last Days Remembered from the Apostles (2Pet // Jude)", "末世好譏誚的人與使徒的預言（彼後∥猶）",
     ["2Pet 3:1-3", "Jude 1:17-18"]),

    # --- Epistles: Romans // Galatians, Pastorals, Body of Christ ---
    ("Acts & Epistles", "Multi-Book", "Abraham Justified by Faith (Rom // Gal)", "亞伯拉罕因信稱義（羅∥加）",
     ["Rom 4:1-25", "Gal 3:6-18"]),
    ("Acts & Epistles", "Multi-Book", "Walking by the Spirit Versus the Flesh (Rom // Gal)", "順從聖靈與體貼肉體（羅∥加）",
     ["Rom 8:1-17", "Gal 5:16-25"]),
    ("Acts & Epistles", "Multi-Book", "Love Fulfills the Whole Law (Rom // Gal)", "愛就完全了律法（羅∥加）",
     ["Rom 13:8-10", "Gal 5:14"]),
    ("Acts & Epistles", "Multi-Book", "Qualifications for Overseers and Elders (1Tim // Titus)", "監督與長老的資格（提前∥多）",
     ["1Tim 3:1-7", "Titus 1:5-9"]),
    ("Acts & Epistles", "Multi-Book", "One Body, Many Members, and Spiritual Gifts", "一身多肢與屬靈恩賜",
     ["Rom 12:4-8", "1Cor 12:12-31", "Eph 4:4-16"]),

    # --- Major OT <-> NT Sustained Parallel Blocks ---
    ("OT-NT Parallels", "Multi-Book", "The New Covenant Promised and Fulfilled", "新約的應許與成全",
     ["Jer 31:31-34", "Heb 8:8-12", "Heb 10:16-17"]),
    ("OT-NT Parallels", "Multi-Book", "Outpouring of the Spirit in the Last Days", "末後的日子聖靈澆灌",
     ["Joel 2:28-32", "Acts 2:17-21"]),
    ("OT-NT Parallels", "Multi-Book", "The Suffering Servant of the LORD", "耶和華受苦的僕人",
     ["Isa 53:1-12", "Acts 8:32-33", "1Pet 2:22-25"]),
    ("OT-NT Parallels", "Multi-Book", "Melchizedek, King of Salem and Eternal Priest", "撒冷王與永遠的祭司麥基洗德",
     ["Gen 14:18-20", "Ps 110:4", "Heb 7:1-17"]),
    ("OT-NT Parallels", "Multi-Book", "The Living Stone and Chosen Cornerstone", "活石與所揀選的房角石",
     ["Ps 118:22-23", "Isa 8:14", "Isa 28:16", "1Pet 2:4-8"]),
    ("OT-NT Parallels", "Multi-Book", "The Institution of the Lord's Supper (Gospels // 1Cor)", "設立主的晚餐（福音書∥林前）",
     ["Matt 26:26-29", "Mark 14:22-25", "Luke 22:17-20", "1Cor 11:23-26"]),
    ("OT-NT Parallels", "Multi-Book", "The New Heavens, New Earth, and Tree of Life", "新天新地與生命樹",
     ["Gen 2:8-10", "Isa 65:17-19", "Ezek 47:1-12", "2Pet 3:13", "Rev 21:1-4", "Rev 22:1-5"]),
]


def load_tc_map():
    if TC_MAP_PATH.exists():
        with open(TC_MAP_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def classify_gospel_era(order_num):
    """Assign chronological Era to Aland Synopsis Tool 3 rows (1..507)."""
    if order_num <= 20:
        return "Prologue & Infancy"
    elif order_num <= 55:
        return "Preparation & Early Ministry"
    elif order_num <= 235:
        return "Galilean Ministry"
    elif order_num <= 375:
        return "Later Judean & Perean Ministry"
    elif order_num <= 485:
        return "Passion Week"
    else:
        return "Resurrection & Ascension"


def classify_gospel_type(books_set):
    g = books_set & {40, 41, 42, 43}
    if g == {40, 41, 42, 43}:
        return "4-Gospel"
    if g == {40, 41, 42}:
        return "Triple-Tradition (Matt-Mark-Luke)"
    if g == {40, 42}:
        return "Double-Tradition (Matt-Luke)"
    if g == {40, 41}:
        return "Matt-Mark"
    if g == {41, 42}:
        return "Mark-Luke"
    if g == {40, 41, 43}:
        return "Matt-Mark-John"
    if g == {40, 42, 43}:
        return "Matt-Luke-John"
    if g == {41, 42, 43}:
        return "Mark-Luke-John"
    if g == {40, 43}:
        return "Matt-John"
    if g == {41, 43}:
        return "Mark-John"
    if g == {42, 43}:
        return "Luke-John"
    if g == {40}:
        return "Unique (Matthew)"
    if g == {41}:
        return "Unique (Mark)"
    if g == {42}:
        return "Unique (Luke)"
    if g == {43}:
        return "Unique (John)"
    return "Other"


def classify_ot_era(order_num, topic_en):
    t = topic_en.lower()
    if order_num <= 18:
        return "Primeval & Patriarchal Genealogies"
    elif order_num <= 145:
        return "Samuel & Saul"
    elif order_num <= 265:
        return "Reign of David"
    elif order_num <= 355:
        return "Reign of Solomon"
    elif order_num <= 595:
        return "Divided Kingdom (Israel & Judah)"
    elif order_num <= 699:
        return "Kingdom of Judah Alone"
    else:
        return "Fall of Jerusalem & Exile Appendix"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tc_map = load_tc_map()

    conn = sqlite3.connect(str(SQLITE_PATH))
    cur = conn.cursor()

    # 1. Load all Tools 0..16 from PARALLEL, and harvest official Topic_TC from Tools 17..29 (mirrors of Tools 4..16)
    official_tc = {}  # (tool_en, num) -> topic_tc
    for t_en in range(4, 17):
        t_tc = t_en + 13
        for num, top in cur.execute("SELECT Number, Topic FROM PARALLEL WHERE Tool=?", (t_tc,)):
            official_tc[(t_en, num)] = clean_topic_tc(top)

    # Parse all tools 0..16
    parsed = defaultdict(list)
    for t in range(17):
        rows = cur.execute(
            "SELECT Number, Topic, Passages FROM PARALLEL WHERE Tool=? ORDER BY Number", (t,)
        ).fetchall()
        for num, top, pas in rows:
            streams = parse_parallel_html(t, num, pas)
            if not streams:
                continue
            topic_en = clean_topic_en(top)
            topic_tc = official_tc.get((t, num), "")
            refs, bcvs = streams_to_refs_and_passages(streams)
            parsed[t].append({
                "tool": t,
                "num": num,
                "topic_en": topic_en,
                "topic_tc": topic_tc,
                "streams": streams,
                "refs": refs,
                "bcvs": bcvs,
                "bcv_set": set(bcvs),
                "books": {x[0] for x in bcvs},
            })

    # Build a lookup of official TC titles by BCV-set from Tools 4..16 so Tool 0 and Tool 3 can inherit them
    tc_candidates_ot = []
    for t in (4, 5, 6):
        for r in parsed[t]:
            if r["topic_tc"]:
                tc_candidates_ot.append((r["bcv_set"], r["topic_tc"], r["topic_en"]))

    tc_candidates_gospel = []
    for t in range(7, 17):
        for r in parsed[t]:
            if r["topic_tc"]:
                tc_candidates_gospel.append((r["bcv_set"], r["topic_tc"], r["topic_en"]))

    def match_official_tc(bcv_set, candidates, threshold=0.80):
        best_score = 0.0
        best_tc = ""
        for c_set, c_tc, _ in candidates:
            sc = jaccard(bcv_set, c_set)
            if sc > best_score:
                best_score = sc
                best_tc = c_tc
        return best_tc if best_score >= threshold else ""

    # =========================================================================
    # DATASET 1: parallels.tsv (True Multi-Passage Parallels Only)
    # =========================================================================
    parallels_rows = []
    existing_sets = []  # list of (bcv_set, books_set, row_dict)

    def is_duplicate_parallel(bcv_set, books_set):
        for es, eb, _ in existing_sets:
            # Exact or near-exact same verse set
            if jaccard(bcv_set, es) >= 0.78:
                return True
            # Same book set and very high overlap
            if books_set == eb and overlap_min(bcv_set, es) >= 0.90 and jaccard(bcv_set, es) >= 0.65:
                return True
        return False

    def add_parallel(cat, ptype, topic_en, topic_tc, streams):
        refs, bcvs = streams_to_refs_and_passages(streams)
        if len(streams) < 2 or not bcvs:
            return False
        bcv_set = set(bcvs)
        books_set = {x[0] for x in bcvs}
        if is_duplicate_parallel(bcv_set, books_set):
            return False
        row = {
            "Category": cat,
            "ParallelType": ptype,
            "Topic_EN": topic_en,
            "Topic_TC": topic_tc,
            "StreamCount": len(streams),
            "BookCount": len(books_set),
            "References": refs,
            "Passages": str(bcvs),
            "_bcv_set": bcv_set,
        }
        parallels_rows.append(row)
        existing_sets.append((bcv_set, books_set, row))
        return True

    # 1a. Curated canonical additions first for clean, comprehensive multi-stream entries
    # (so e.g. Ten Commandments, Hezekiah/Isa 36-39, Fall of Jerusalem/Jer 52, Ps 14//53, Eph//Col, 2Pet//Jude are canonical!)
    for cat, ptype, ten, ttc, ref_list in CANONICAL_ADDITIONS:
        streams = [parse_ref_string(r) for r in ref_list]
        streams = [s for s in streams if s]
        add_parallel(cat, ptype, ten, ttc, streams)

    # 1b. Tools 4..12 (official English + Chinese mirrored parallels)
    tool_cat = {
        4: "Pentateuch & Law",
        5: "Historical",
        6: "Psalms & Wisdom",
        7: "Gospels",
        8: "Gospels",
        9: "Gospels",
        10: "Gospels",
        11: "Gospels",
        12: "Gospels",
    }
    for t in (4, 5, 6, 7, 8, 9, 10, 11, 12):
        for r in parsed[t]:
            if len(r["streams"]) < 2:
                continue
            cat = tool_cat[t]
            if cat == "Gospels":
                ptype = classify_gospel_type(r["books"])
            else:
                ptype = "Multi-Book" if len(r["books"]) >= 2 else "Same-Book Doublet"
            add_parallel(cat, ptype, r["topic_en"], r["topic_tc"], r["streams"])

    # 1c. Tool 1 (OT Pentateuch/History parallels not already covered)
    for r in parsed[1]:
        if len(r["streams"]) < 2:
            continue
        ptype = "Multi-Book" if len(r["books"]) >= 2 else "Same-Book Doublet"
        ttc = match_official_tc(r["bcv_set"], tc_candidates_ot, threshold=0.75)
        add_parallel("Pentateuch & Law", ptype, r["topic_en"], ttc, r["streams"])

    # 1d. Tool 0 (OT Harmony multi-passage rows not already covered)
    for r in parsed[0]:
        if len(r["streams"]) < 2:
            continue
        ptype = "Multi-Book" if len(r["books"]) >= 2 else "Same-Book Doublet"
        ttc = match_official_tc(r["bcv_set"], tc_candidates_ot, threshold=0.75)
        cat = "Historical"
        if r["books"] <= {1, 2, 3, 4, 5}:
            cat = "Pentateuch & Law"
        add_parallel(cat, ptype, r["topic_en"], ttc, r["streams"])

    # 1e. Tool 3 (Aland Gospel Synopsis multi-passage rows not already covered)
    for r in parsed[3]:
        if len(r["streams"]) < 2:
            continue
        ptype = classify_gospel_type(r["books"])
        ttc = match_official_tc(r["bcv_set"], tc_candidates_gospel, threshold=0.75)
        add_parallel("Gospels", ptype, r["topic_en"], ttc, r["streams"])

    # Sort parallels.tsv cleanly by Category canonical order, then first BCV
    CAT_ORDER = {
        "Pentateuch & Law": 1,
        "Historical": 2,
        "Psalms & Wisdom": 3,
        "Prophets": 4,
        "Gospels": 5,
        "Acts & Epistles": 6,
        "OT-NT Parallels": 7,
    }
    parallels_rows.sort(key=lambda r: (CAT_ORDER.get(r["Category"], 99), min(r["_bcv_set"])))
    for idx, r in enumerate(parallels_rows, 1):
        r["ID"] = f"PAR{idx:04d}"

    # =========================================================================
    # DATASET 2: gospel_harmony.tsv (Full 4-Column Chronological Gospel Harmony)
    # =========================================================================
    gospel_rows = []
    for idx, r in enumerate(parsed[3], 1):
        by_b = defaultdict(list)
        for st in r["streams"]:
            for bcv in st:
                by_b[bcv[0]].append(bcv)
        matt = format_bcvs_compact(by_b[40])
        mark = format_bcvs_compact(by_b[41])
        luke = format_bcvs_compact(by_b[42])
        john = format_bcvs_compact(by_b[43])
        other_bcvs = []
        for b in sorted(by_b):
            if b not in (40, 41, 42, 43):
                other_bcvs.extend(by_b[b])
        other_nt = format_bcvs_compact(other_bcvs)

        # Canonical ordered streams: Matt, Mark, Luke, John, Other
        ordered_streams = [by_b[b] for b in (40, 41, 42, 43) if by_b[b]]
        if other_bcvs:
            ordered_streams.append(other_bcvs)
        refs, bcvs = streams_to_refs_and_passages(ordered_streams)
        ttc = match_official_tc(r["bcv_set"], tc_candidates_gospel, threshold=0.80)

        gospel_rows.append({
            "HarmonyOrder": idx,
            "ID": f"GH{idx:03d}",
            "Era": classify_gospel_era(idx),
            "ParallelType": classify_gospel_type(r["books"]),
            "Topic_EN": r["topic_en"],
            "Topic_TC": ttc,
            "Matthew": matt,
            "Mark": mark,
            "Luke": luke,
            "John": john,
            "OtherNT": other_nt,
            "References": refs,
            "Passages": str(bcvs),
        })

    # =========================================================================
    # DATASET 3: ot_harmony.tsv (Full Chronological OT Historical Harmony)
    # =========================================================================
    ot_rows = []
    for idx, r in enumerate(parsed[0], 1):
        by_b = defaultdict(list)
        for st in r["streams"]:
            for bcv in st:
                by_b[bcv[0]].append(bcv)
        sam_kgs_bcvs = []
        for b in (9, 10, 11, 12):
            sam_kgs_bcvs.extend(by_b[b])
        chr_bcvs = []
        for b in (13, 14):
            chr_bcvs.extend(by_b[b])
        other_bcvs = []
        for b in sorted(by_b):
            if b not in (9, 10, 11, 12, 13, 14):
                other_bcvs.extend(by_b[b])

        sam_kgs = format_bcvs_compact(sam_kgs_bcvs)
        chron = format_bcvs_compact(chr_bcvs)
        other_ot = format_bcvs_compact(other_bcvs)

        ordered_streams = [x for x in (sam_kgs_bcvs, chr_bcvs, other_bcvs) if x]
        refs, bcvs = streams_to_refs_and_passages(ordered_streams)

        if sam_kgs and chron and other_ot:
            ptype = "Sam/Kgs-Chronicles-Other"
        elif sam_kgs and chron:
            ptype = "Sam/Kgs-Chronicles"
        elif sam_kgs and other_ot:
            ptype = "Sam/Kgs-Other"
        elif chron and other_ot:
            ptype = "Chronicles-Other"
        elif sam_kgs:
            ptype = "Unique (Samuel-Kings)"
        elif chron:
            ptype = "Unique (Chronicles)"
        else:
            ptype = "Other OT"

        ttc = match_official_tc(r["bcv_set"], tc_candidates_ot, threshold=0.80)
        ot_rows.append({
            "HarmonyOrder": idx,
            "ID": f"OTH{idx:03d}",
            "Era": classify_ot_era(idx, r["topic_en"]),
            "ParallelType": ptype,
            "Topic_EN": r["topic_en"],
            "Topic_TC": ttc,
            "Samuel_Kings": sam_kgs,
            "Chronicles": chron,
            "OtherPassages": other_ot,
            "References": refs,
            "Passages": str(bcvs),
        })

    # Fill Topic_TC from tc_map where still empty, and generate Topic_SC via OpenCC
    missing_tc = set()
    for dataset in (parallels_rows, gospel_rows, ot_rows):
        for r in dataset:
            if not r["Topic_TC"]:
                r["Topic_TC"] = tc_map.get(r["Topic_EN"], "")
            if not r["Topic_TC"]:
                missing_tc.add(r["Topic_EN"])
            r["Topic_SC"] = T2S.convert(r["Topic_TC"]) if r["Topic_TC"] else ""

    # Write TSVs
    def write_tsv(path, fieldnames, rows):
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(
                f, fieldnames=fieldnames, delimiter="\t",
                extrasaction="ignore", lineterminator="\n"
            )
            w.writeheader()
            w.writerows(rows)

    write_tsv(
        OUT_DIR / "parallels.tsv",
        ["ID", "Category", "ParallelType", "Topic_EN", "Topic_TC", "Topic_SC",
         "StreamCount", "BookCount", "References", "Passages"],
        parallels_rows,
    )
    write_tsv(
        OUT_DIR / "gospel_harmony.tsv",
        ["HarmonyOrder", "ID", "Era", "ParallelType", "Topic_EN", "Topic_TC", "Topic_SC",
         "Matthew", "Mark", "Luke", "John", "OtherNT", "References", "Passages"],
        gospel_rows,
    )
    write_tsv(
        OUT_DIR / "ot_harmony.tsv",
        ["HarmonyOrder", "ID", "Era", "ParallelType", "Topic_EN", "Topic_TC", "Topic_SC",
         "Samuel_Kings", "Chronicles", "OtherPassages", "References", "Passages"],
        ot_rows,
    )

    # Summary stats
    print(f"parallels.tsv:      {len(parallels_rows):4d} rows")
    cat_counts = defaultdict(int)
    for r in parallels_rows:
        cat_counts[r["Category"]] += 1
    for c, n in sorted(cat_counts.items(), key=lambda x: CAT_ORDER.get(x[0], 99)):
        print(f"  - {c}: {n}")
    print(f"gospel_harmony.tsv: {len(gospel_rows):4d} rows")
    print(f"ot_harmony.tsv:     {len(ot_rows):4d} rows")
    print(f"Unique Topic_EN still needing Topic_TC: {len(missing_tc)}")

    if missing_tc:
        missing_path = WORKSPACE / "scripts" / "missing_topic_tc.json"
        with open(missing_path, "w", encoding="utf-8") as f:
            json.dump(sorted(missing_tc), f, ensure_ascii=False, indent=2)
        print(f"Saved missing Topic_EN list to {missing_path}")


if __name__ == "__main__":
    main()
