"""Квантили, стоимость, сервер, график и вывод по журналу."""
import json, math, sys
from pathlib import Path
OUT = Path(__file__).resolve().parent / ("mock" if "--mock" in sys.argv else "results")
meta = json.loads((OUT / "meta.json").read_text(encoding="utf-8"))
C, S, usd = meta["config"], meta["config"]["server"], meta["usd_rub"]
rows = [json.loads(l) for l in open(OUT / "log.jsonl", encoding="utf-8")]

def q(v, p):  # метод ближайшего ранга
    return sorted(v)[math.ceil(p * len(v)) - 1] if v else "н/д"

md = [f"# Результаты прогона {meta['date']}", f"Курс ЦБ РФ: {usd} ₽/$. Комиссия OpenRouter {C['openrouter_fee']:.1%} уже включена в стоимость вызовов его моделей.", ""]
stats = {}
for m in C["models"]:
    r = [x for x in rows if x["model"] == m["id"]]
    cost = [x["cost_usd"] for x in r if x["cost_usd"] is not None]
    missing = len(r) - len(cost)
    total = sum(c.get("cost_usd") or 0 for x in r for c in x["detail"]) * usd
    ok = sum(x["solved"] for x in r)
    providers = sorted({f"{c.get('provider')} / {c.get('model_version')}" for x in r for c in x["detail"] if c.get("provider")})
    md += [f"## {m['id']}", f"Запусков: {len(r)}, решено: {ok}, ошибок: {sum(x['status']=='error' for x in r)}, "
           f"запусков без данных о стоимости: {missing}.", f"Провайдер / версия: {'; '.join(providers) or 'н/д'}. Параметры: {m['params']}.", "",
           "| Показатель за запуск | p50 | p90 | p95 | n |", "|---|---|---|---|---|"]
    for name, f in [("Время, с", lambda x: x["seconds"]), ("Входные токены", lambda x: x["input_tokens"]),
                    ("Выходные токены", lambda x: x["output_tokens"]),
                    ("Всего токенов", lambda x: None if None in (x["input_tokens"], x["output_tokens"]) else x["input_tokens"] + x["output_tokens"])]:
        v = [f(x) for x in r if f(x) is not None]
        md.append(f"| {name} | {q(v,.5)} | {q(v,.9)} | {q(v,.95)} | {len(v)} |")
    failed = sorted({x["case"] for x in r if not x["solved"]})
    md += ["", f"Нерешённые случаи: {', '.join(failed) or 'нет'}.", ""]
    out = [x["output_tokens"] for x in r if x["output_tokens"] is not None]
    stats[m["id"]] = dict(n=len(r), ok=ok, total=total, per=total / ok if ok else None, open=m["open"], missing=missing,
                          p95=q([x["seconds"] for x in r], .95), out=sum(out) / len(out) if out else None,
                          calls=sum(x["calls"] for x in r) / len(r))

N, fixed = C["monthly_tasks"], C["fixed_api_rub"]
md += ["## Стоимость через API", f"Нагрузка: {N} решённых задач в месяц. Фиксированные платежи: {fixed} ₽ в месяц (допущение).", "",
       "| Модель | Запусков | Решено | Расходы на набор, ₽ | Переменные на решённую, ₽ | Бюджет в месяц, ₽ | Полная цена задачи, ₽ |", "|---|---|---|---|---|---|---|"]
for k, s in stats.items():
    if s["per"] is None:
        md.append(f"| {k} | {s['n']} | 0 | {s['total']:.4f} | нельзя оценить | — | — |")
    else:
        b = N * s["per"] + fixed
        md.append(f"| {k} | {s['n']} | {s['ok']} | {s['total']:.4f} | {s['per']:.5f} | {b:.0f} | {b/N:.3f} |")
if any(s["missing"] for s in stats.values()):
    md.append("\n**Внимание:** часть запусков без данных о стоимости, расходы занижены.")
ex = next((x for x in rows if x["cost_usd"]), None)
if ex:
    md += ["", "### Пример расчёта", f"{ex['case']}, {ex['model']}, вызовов {ex['calls']}: {ex['input_tokens']} входных и {ex['output_tokens']} выходных токенов; "
           f"{ex['cost_usd']:.8f} $ × {usd} = {ex['cost_usd']*usd:.5f} ₽."]

op = next(k for k, s in stats.items() if s["open"]); o = stats[op]
if not o["ok"] or not o["out"]:
    md.append("\nОткрытая модель не решила задач или нет токенов: сервер оценить нельзя.")
else:
    rate = o["ok"] / o["n"]
    attempts_per_solved = 1 / rate
    out_per_call = o["out"] / o["calls"]
    sec_per_solved = o["out"] * attempts_per_solved / S["tok_s_batch"]
    capacity = S["work_hours_month"] * 3600 * S["utilisation"] / sec_per_solved
    parts = {"Амортизация": S["price_rub"] / S["life_months"], "Электричество в простое": S["idle_kw"] * 730 * S["kwh_rub"],
             "Размещение": S["hosting_rub"], "Обслуживание": S["maintenance_hours"] * S["hour_rub"], "ВМ сервиса": S["service_vm_rub"]}
    F = sum(parts.values())
    v = sec_per_solved / 3600 * S["load_extra_kw"] * S["kwh_rub"]
    server = lambda n: max(1, math.ceil(n / capacity)) * F + v * n
    peak_h = N * S["peak_day_share"] * sec_per_solved / 3600
    md += ["", "## Свой сервер (RTX 4090, открытая модель)", "| Постоянные расходы в месяц | ₽ |", "|---|---|"]
    md += [f"| {k} | {x:.0f} |" for k, x in parts.items()] + [f"| **Итого** | **{F:.0f}** |", "",
           f"Переменные (электричество под нагрузкой): {v:.5f} ₽ на решённую задачу.",
           f"Выход на вызов (замер по API): {out_per_call:.0f} токенов, вызовов на запуск: {o['calls']:.2f}, доля решённых: {rate:.0%}.",
           f"Предел мощности: **{capacity:,.0f}** решённых задач в месяц. Пиковый день ({S['peak_day_share']:.0%} месяца) занимает {peak_h:.2f} ч GPU.",
           f"Внешние платные сервисы при локальном запуске не нужны: поиск локальный. При {N} задачах сервер стоит {server(N):.0f} ₽ в месяц."]

    ok = {k: s for k, s in stats.items() if s["per"] is not None}
    lines = {f"API {k}": (lambda p: lambda n: fixed + p * n)(s["per"]) for k, s in ok.items()}
    lines["Свой сервер"] = server
    hi = max(1e7, capacity * 3)
    grid = sorted(set([100 * (hi / 100) ** (i / 600) for i in range(601)] + [N, capacity, capacity * 1.0001]))
    ys = [f(n) for f in lines.values() for n in grid]
    lo_y, hi_y = math.log10(min(ys)), math.log10(max(ys))
    X = lambda n: 80 + 700 * math.log(n / 100) / math.log(hi / 100)
    Y = lambda c: 450 - 410 * (math.log10(c) - lo_y) / (hi_y - lo_y)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 600" font-family="sans-serif" font-size="12">',
           '<rect width="820" height="600" fill="white"/>', '<path d="M80 40V450H780" stroke="black" fill="none"/>',
           '<text x="80" y="22">Расходы в месяц, ₽ (лог. шкала)</text>', '<text x="300" y="490">Решённых задач в месяц (лог. шкала)</text>']
    for e in range(2, int(math.log10(hi)) + 1):
        svg.append(f'<text x="{X(10**e):.0f}" y="468" text-anchor="middle">{10**e:,}</text>')
    for e in range(math.ceil(lo_y), int(hi_y) + 1):
        svg.append(f'<text x="74" y="{Y(10**e):.0f}" text-anchor="end">{10**e:,}</text>')
    for n, t in [(N, "ожидаемая нагрузка"), (capacity, "предел сервера")]:
        svg.append(f'<path d="M{X(n):.1f} 40V450" stroke="gray" stroke-dasharray="4"/><text x="{X(n)+4:.1f}" y="52">{t}</text>')
    for i, (name, f) in enumerate(lines.items()):
        col = ["#1f77b4", "#2ca02c", "#d62728", "#000000"][i % 4]
        svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2" points="' + " ".join(f"{X(n):.1f},{Y(f(n)):.1f}" for n in grid) + '"/>')
        svg.append(f'<text x="80" y="{515+18*i}" fill="{col}">— {name}</text>')

    md += ["", "## Где сервер дешевле API"]
    cheapest = min(ok, key=lambda k: ok[k]["per"])
    for k, s in ok.items():
        name = f"API {k}"
        cheaper = [n for n in grid if server(n) < lines[name](n)]
        if cheaper:
            n0 = cheaper[0]
            svg.append(f'<circle cx="{X(n0):.1f}" cy="{Y(server(n0)):.1f}" r="4"/><text x="{X(n0)+5:.1f}" y="{Y(server(n0))+14:.1f}">{n0:,.0f}</text>')
            gaps = any(server(n) >= lines[name](n) for n in grid if n > n0)
            md.append(f"- Против {name}: впервые дешевле примерно с {n0:,.0f} задач в месяц" + (" (на ступенях добавления серверов возможны обратные пересечения, см. график)." if gaps else "."))
        else:
            md.append(f"- Против {name}: экономии нет до {hi:,.0f} задач. На один сервер приходится {F/capacity:.4f} ₽ постоянных расходов на задачу при полной загрузке, а через API задача стоит {s['per']:.4f} ₽.")
    (OUT / "chart.svg").write_text("\n".join(svg) + "</svg>", encoding="utf-8")
    md += [f"\nСамый дешёвый вариант по API: {cheapest}.", "", "![График](chart.svg)"]

    # выбор: среди моделей с долей решённых не хуже лучшей минус 5 п.п. берём самую дешёвую
    best = max(s["ok"] / s["n"] for s in ok.values())
    pick = min((k for k in ok if ok[k]["ok"] / ok[k]["n"] >= best - 0.05), key=lambda k: ok[k]["per"])
    p = ok[pick]
    md += ["", "## Решение для пилота",
           f"Выбираем **{pick} по API**: решено {p['ok']} из {p['n']}, p95 времени {p['p95']} с, бюджет {N*p['per']+fixed:.0f} ₽ в месяц против {server(N):.0f} ₽ за свой сервер.",
           "Правило выбора: доля решённых не ниже лучшей минус 5 п.п., из таких моделей самая дешёвая.",
           "Пересматриваем при приближении нагрузки к точке пересечения (если она есть в разделе выше), смене тарифов или состава задач, "
           "падении доли решённых на реальных счетах или запрете передавать счета внешним сервисам."]
md += ["", "## Оговорки", f"- p95 считается по ближайшему рангу. При 60 запусках выше него лишь 3 наблюдения, а 20 входов повторены 3 раза, поэтому оценка грубая.",
       "- Стоимость человека на проверке в расчёт не входит. Нерешённая задача при ручном вводе стоит около 90 ₽, поэтому доля решённых важнее разницы в цене токенов."]
(OUT / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("Готово:", OUT / "RESULTS.md")
