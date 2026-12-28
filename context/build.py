"""Сборка контекста: по тексту счёта находит поставщика в справочнике и повторы в журнале."""
import csv, json, re, sys
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
THRESHOLD, MARGIN = 0.85, 0.08

def read(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))

def norm_name(s):
    s = s.lower().replace("ё", "е")
    s = re.sub(r"общество с ограниченной ответственностью|\b(ооо|ао|пао|зао|ип)\b", " ", s)
    return " ".join(re.findall(r"[a-zа-я0-9]+", s))

def norm_number(s):
    return s.upper().translate(str.maketrans("ABCEHKMOPTX", "АВСЕНКМОРТХ"))

def build_context(text):
    suppliers = read("suppliers.csv")
    buyer = json.loads((DATA / "config.json").read_text())["buyer_inn"]

    # ИНН берём только после метки «ИНН» в строке поставщика
    line = re.search(r"^Поставщик:(.*)$", text, re.M)
    seller = line.group(1) if line else ""
    m = re.search(r"ИНН\s*((?:\d[ ]?){9,11}\d)", seller)
    inn = re.sub(r"\s", "", m.group(1)) if m else None
    if inn == buyer:
        inn = None
    name = norm_name(seller.split("ИНН")[0])

    scores = {}
    for s in suppliers:
        variants = [s["name"], *filter(None, s["aliases"].split(";"))]
        scores[s["id"]] = max(SequenceMatcher(None, name, norm_name(v)).ratio() for v in variants) if name else 0
    ranked = sorted(scores, key=scores.get, reverse=True)
    best = scores[ranked[0]]
    by_name = [i for i in ranked if scores[i] >= THRESHOLD and best - scores[i] <= MARGIN]
    by_inn = [s["id"] for s in suppliers if s["inn"] == inn]

    if by_inn:
        other = [i for i in by_name if i not in by_inn and scores[i] == 1]
        status, ids = ("ambiguous", by_inn + other) if other else ("found", by_inn)
    elif by_name:
        status = "found" if len(by_name) == 1 and not inn else "ambiguous"
        ids = by_name
    else:
        status, ids = "not_found", []

    duplicate = False
    num = re.search(r"№\s*(\S+)(?:\s+от\s+\d{2}\.\d{2}\.(\d{4}))?", text)
    if status == "found" and num and num.group(2):
        duplicate = any(
            r["supplier_id"] == ids[0]
            and norm_number(r["number"]) == norm_number(num.group(1))
            and r["date"][:4] == num.group(2)
            for r in read("invoices.csv"))

    return {"status": status, "duplicate": duplicate,
            "suppliers": [s for s in suppliers if s["id"] in ids]}

if __name__ == "__main__":
    print(json.dumps(build_context(sys.stdin.read()), ensure_ascii=False, indent=2))
