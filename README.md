# CPG-RuleCheck

Deterministic US FDA, USDA, Supplement Facts, Big 9 Allergen & California Prop 65 regulatory compliance engine (**0% LLMs in calculations**) for CPG brands, cosmetics, supplements, and AI agents (**21 CFR §101.9 / §101.12 / §101.36 / Part 700 / Parts 73–74**, **FALCPA / FASTER Act Big 9 Allergens**, **CA OEHHA Prop 65**, **USDA FoodData Central**).

> Repo público MIT: [github.com/paaherre/cpg-labelcheck](https://github.com/paaherre/cpg-labelcheck) · Landing en vivo: [cpg-labelcheck.paaherre.workers.dev](https://cpg-labelcheck.paaherre.workers.dev/)

## 50-Case Regulatory Benchmark (`bench/report.md`)

Evaluated across 50 reproducible ground-truth cases (`21 CFR §101.9`, `21 CFR §101.12`, `21 CFR Part 700`, and real USDA FoodData Central panels). See full details and failure breakdown in [bench/report.md](bench/report.md).

| System / Model | Score | Accuracy | `21_cfr_101_9` | `21_cfr_101_12` | `21_cfr_700` | `usda_nutrition_panel` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **cpg-rulecheck (deterministic)** | **50/50** | **100.0%** | 16/16 (100%) | 13/13 (100%) | 11/11 (100%) | 10/10 (100%) |
| **Gemini Web (`Neon`)** | 49/50 | 98.0% | 16/16 (100%) | 13/13 (100%) | 11/11 (100%) | 9/10 (90.0%) |
| **Microsoft Copilot (`Automático`)** | 46/50 | 92.0% | 14/16 (87.5%) | 13/13 (100%) | 10/11 (90.9%) | 9/10 (90.0%) |
| **ChatGPT Web (`auto: gpt-6/mini`)** | 42/50 | 84.0% | 15/16 (93.8%) | 13/13 (100%) | 11/11 (100%) | **3/10 (30.0%)** |

## Estructura (Semana 1 — Validación, Foso SHA-256 & Auditor Unificado)

```text
cpg-labelcheck/                    # (Repositorio remoto histórico; paquete Python: cpg_rulecheck)
├── scripts/
│   ├── fetch_raw.py           # Descarga oficial eCFR Parts 101/700/73/74 + USDA + registro SHA-256 Prop 65 manual
│   └── normalize_preview.py   # Snapshot SQLite read-only (280 CFR, 218 colorantes, 1015 Prop 65, 424 USDA)
├── bench/
│   ├── cases.jsonl            # 50 casos verificados con ground truth regulatorio exacto
│   ├── run_benchmark.py       # Runner determinístico y generador de bench/report.md
│   └── report.md              # Scoreboard comparativo (motor determinístico vs. LLMs)
├── examples/
│   ├── sku_oat_almond_bar.json   # Ejemplo alimento (USDA + RACC + Big 9 + Carmine + Prop 65)
│   ├── sku_sleep_supplement.json # Ejemplo suplemento (§101.36 + Blend + Big 9 + Blue 1 + Prop 65)
│   └── sku_eye_cosmetic.json     # Ejemplo cosmético área de ojos (Part 700 + Part 73/74 + Prop 65)
├── landing/
│   ├── index.html             # Landing estática para Cloudflare Workers ($0) + Formspree
│   └── llms.txt               # Resumen machine-readable para agentes de código y LLM crawlers
├── src/cpg_rulecheck/
│   ├── cli.py                 # CLI unificada (`audit`, `supplement`, `allergens`, `prop65`, `color`)
│   └── engine/                # Motor determinístico (0% LLMs): §101.9, §101.12, §101.36, Part 700, 73/74, Prop 65, Big 9, USDA
├── tests/                     # Suite pytest hermética + validación sobre snapshot vivo
├── LICENSE                    # Licencia MIT
└── data/                      # Datos crudos y snapshots (ignorado en git)
```

## Inicio rápido

```powershell
python scripts/fetch_raw.py
python scripts/normalize_preview.py
pytest -v
python bench/run_benchmark.py --report
```

Auditar un SKU completo o ejecutar chequeos individuales desde la CLI:

```powershell
$env:PYTHONPATH = "src"
python -m cpg_rulecheck.cli audit examples/sku_oat_almond_bar.json --markdown
python -m cpg_rulecheck.cli audit examples/sku_sleep_supplement.json --markdown
python -m cpg_rulecheck.cli audit examples/sku_eye_cosmetic.json --markdown
python -m cpg_rulecheck.cli allergens --ingredients "Oats, Tahini, Almond butter" --contains "Contains: Almond"
python -m cpg_rulecheck.cli prop65 --chemical "Lead" --ppm 0.02 --daily-g 40
python -m cpg_rulecheck.cli color --name "FD&C Yellow No. 6" --domain cosmetic --eye-area
```

Para sumar LLMs frontera al comparativo en `bench/report.md`:

```powershell
# Con API key (en .env o variable de entorno):
python bench/run_benchmark.py --mode llm --provider openai --model gpt-4o-mini --report
python bench/run_benchmark.py --mode llm --provider gemini --model gemini-2.5-flash --report

# Sin API key ($0, copiando y pegando en chat web):
python bench/run_benchmark.py --export-pack
```
