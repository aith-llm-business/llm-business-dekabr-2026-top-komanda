# Чекпоинт 3. Экономика LLM-пайплайна

Пайплайн: текст счёта → поиск по справочнику (`context/`) → модель → карточка счёта для бухгалтера.

**Задача решена**, если действие верное (`record`, `duplicate` или `clarify`), а для `record` и `duplicate` также верны поставщик, номер, дата и сумма. Для `clarify` нужно непустое сообщение. Эталоны берутся из `tests/cases.json`.

## Запуск
Нужен Python 3.9+. Claude вызывается через API Disputa, открытая модель через OpenRouter. Из корня репозитория:

```bash
# в .env: OPENAI_BASE_URL, OPENAI_API_KEY (Disputa), OPENROUTER_API_KEY
python3 economics/run.py --list    # доступные модели
python3 economics/run.py           # 20 случаев × 3 повтора × 3 модели
python3 economics/analyze.py       # пересчёт по журналу, без API
```
Результаты в `economics/results/`: `log.jsonl`, `meta.json` (тарифы, курс, настройки), `RESULTS.md`, `chart.svg`.
Проверка кода без ключа: добавьте `--mock` к обеим командам (это не результаты замеров).

Для Disputa стоимость рассчитана как токены × прайс-тариф модели (`price_usd_per_m` в `config.json`). Это оценка, а не списание Disputa.

## Открытая модель
gpt-oss-20b, лицензия Apache 2.0, веса: https://huggingface.co/openai/gpt-oss-20b . Свой сервер разрешён лицензией.

## Источники (проверены 28.12.2026)
- Тарифы: https://openrouter.ai/openai/gpt-oss-20b , https://openrouter.ai/anthropic/claude-haiku-5.5 , https://openrouter.ai/blog/insights/claude-opus-vs-sonnet-vs-haiku/ . Применённые тарифы и стоимость вызовов сохраняются при прогоне.
- Скорость и память RTX 4090: https://fastgpu.co/llm-tokens-per-second (1094 ток/с при 16 пользователях) и https://dev.to/fastgpu/self-hosting-gpt-oss-20b-gpt-oss-120b-muse-glimmer-15-30b-vllm-speed-cloud-gpu-cost-2027-1k9o (веса 13,8 ГБ, KV-кэш на 139 тыс. токенов).
- Цена сборки с RTX 4090 (600–900 тыс. ₽): https://prem.agmind.dev/blog/skolko-stoit-server-dlya-ai/

## Конфигурация сервера
1 × RTX 4090 24 ГБ, 128 ГБ RAM, 2 ТБ NVMe, vLLM. Веса 13,8 ГБ помещаются в 24 ГБ, остаток идёт на KV-кэш: 16 параллельных запросов по несколько тысяч токенов укладываются с запасом.

## Допущения (меняются в `config.json`)
700 тыс. ₽ на 36 месяцев; 100 Вт в простое и ещё 500 Вт под нагрузкой; 8 ₽/кВт·ч; размещение 5 000 ₽; обслуживание 8 ч по 900 ₽; ВМ сервиса 2 000 ₽; 168 рабочих часов в месяц с загрузкой 50%; 30% месячного объёма в пиковый день; 4 000 задач в месяц. Замер скорости взят из чужого опыта на других длинах запроса, чтение входа отдельно не учитывается.
