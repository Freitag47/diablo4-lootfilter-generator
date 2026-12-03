#!/usr/bin/env python3
"""
Top up data/uniques.json with uniques the D4LootBench snapshot doesn't know yet.

D4LootBench's d4-data.json stopped at Season 14, so newer uniques, unique charms
and runewords come straight from DiabloTools/d4data instead:

  1. Grab the CoreTOC of the current patch (about 45 MB):
     https://raw.githubusercontent.com/DiabloTools/d4data/master/json/base/CoreTOC.dat.json
  2. python tools/add_d4data_uniques.py path/to/CoreTOC.dat.json

Existing entries are kept as they are; only missing ids are appended, with their
English name read from d4data's StringList files (one small download each).
Run it again after tools/generate_affixes.py, which rewrites uniques.json.
"""
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ITEM_GROUP = "73"       # SNO group of items in CoreTOC
# Gear uniques, unique charms and runewords. A bare "_Unique_" would also catch
# fish, quest items and reputation caches.
WANTED = re.compile(
    r"^(?:(?:[SX]\d+|x1|BSK)_)*(?:1H|2H)?(?:Axe|Bow|Crossbow|Dagger|Flail|Focus|"
    r"Mace|Polearm|Scythe|Shield|Staff|Sword|Totem|Wand|Glaive|Quarterstaff|"
    r"Amulet|Boots|Chest|Gloves?|Helm|Pants|Ring)_Unique_"
    r"|^Talisman_Charm_Unique_|^S\d+_Charm_Unique_|^Runeword_")
STRINGS = ("https://raw.githubusercontent.com/DiabloTools/d4data/master/"
           "json/enUS_Text/meta/StringList/Item_{}.stl.json")


def norm(s: str) -> str:
    s = s.strip().lstrip("+%").strip().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def display_name(internal):
    try:
        with urllib.request.urlopen(STRINGS.format(internal), timeout=60) as r:
            doc = json.load(r)
    except Exception:
        return None
    return next((e.get("szText") for e in doc.get("arStrings", [])
                 if e.get("szLabel") == "Name"), None)


def main():
    toc = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(__file__).resolve().parent.parent / "data" / "uniques.json"
    doc = json.loads(out.read_text(encoding="utf-8"))
    have = {int(u["hash"], 16) for u in doc["uniques"]}

    todo = sorted((int(k), v) for k, v in toc[ITEM_GROUP].items()
                  if WANTED.search(v) and int(k) not in have)
    print(f"{len(todo)} items not in uniques.json yet, fetching names ...")
    with ThreadPoolExecutor(16) as pool:
        names = list(pool.map(display_name, [v for _k, v in todo]))

    added = 0
    for (sno, internal), name in zip(todo, names):
        # placeholders and untranslated items aren't in the game proper
        if not name or re.search(r"\[PH\]|\(PH\)", name) or name == internal:
            continue
        doc["uniques"].append({"hash": f"0x{sno:08X}", "name": name,
                               "internal": internal, "classes": [],
                               "keys": [norm(name)]})
        added += 1

    doc["_meta"]["d4data_topup"] = (f"{added} entries added from DiabloTools/d4data "
                                    "(MIT) by tools/add_d4data_uniques.py")
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"added {added}, skipped {len(todo) - added} without a name; wrote {out}")


if __name__ == "__main__":
    main()
