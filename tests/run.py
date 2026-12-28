import json, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from context.build import build_context

cases = json.loads((root / "tests/cases.json").read_text(encoding="utf-8"))
passed, by_kind = 0, {}
for c in cases:
    r = build_context(c["input"])
    got = {"status": r["status"], "supplier_ids": sorted(s["id"] for s in r["suppliers"]), "duplicate": r["duplicate"]}
    ok = got == c["expected"]
    passed += ok
    k = by_kind.setdefault(c["kind"], [0, 0]); k[0] += ok; k[1] += 1
    print(c["id"], "OK  " if ok else "FAIL", c["description"], "" if ok else f"| ждали {c['expected']} | получили {got}")
print(f"\nДоля корректных выборок: {passed}/{len(cases)} = {passed/len(cases):.0%}")
for k, (a, b) in by_kind.items():
    print(f"  {k}: {a}/{b}")
