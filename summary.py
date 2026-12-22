"""Сводка по generated/*.jsonl: python3 summary.py (только стандартная библиотека)."""
import json, pathlib
from collections import Counter

ROOT = pathlib.Path(__file__).parent / "generated"
load = lambda n: [json.loads(l) for l in (ROOT / f"{n}.jsonl").read_text().splitlines()]
n, race = Counter(), Counter()
bad = []
for r in load("pilot") + load("context") + load("codex"):
    _, arm, model, _ = r["id"].split("-")
    key = (model, arm)
    n[key] += 1
    if not r["r"]["seq"] or any(r["r"][m]["race_rounds"] for m in ("plain", "stress")):
        race[key] += 1; bad.append(r["id"])
print("модель    запрос  решений  с гонкой")
for k in sorted(n):
    print(f"{k[0]:<9} {k[1]:<7} {n[k]:>7} {race[k]:>9}")
print(f"итого: {sum(n.values())}, с гонкой: {sum(race.values())} {bad}\n")
rows = load("mixed-claude") + load("mixed-codex")
for fixed in (False, True):
    v = [r for r in rows if r["fixed_deposit"] is fixed]
    for m in ("plain", "stress"):
        lost = [r[m]["withdraw_lost_rounds"] for r in v]
        print(f"deposit {'исправленная' if fixed else 'старая':<13} {m:<7} списания стёрты: файлов {sum(x > 0 for x in lost)}/{len(v)}, раундов {sum(lost)}/{20 * len(v)}")
