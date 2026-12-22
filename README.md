# CPG-RuleCheck

Deterministic US FDA & USDA regulatory and nutrition compliance engine (**0% LLMs in calculations**) for CPG brands, supplements, cosmetics, and AI agents (**21 CFR §101.9 / §101.12 / Part 700**, **USDA FoodData Central**).

> Repo público MIT: [github.com/paaherre/cpg-labelcheck](https://github.com/paaherre/cpg-labelcheck) · Landing en vivo: [cpg-labelcheck.paaherre.workers.dev](https://cpg-labelcheck.paaherre.workers.dev/)

## 50-Case Regulatory Benchmark (`bench/report.md`)

Evaluated across 50 reproducible ground-truth cases (`21 CFR §101.9`, `21 CFR §101.12`, `21 CFR Part 700`, and real USDA FoodData Central panels). See full details and failure breakdown in [bench/report.md](bench/report.md).

| System / Model | Score | Accuracy | `21_cfr_101_9` | `21_cfr_101_12` | `21_cfr_700` | `usda_nutrition_panel` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **cpg-rulecheck (deterministic)** | **50/50** | **100.0%** | 16/16 (100%) | 13/13 (100%) | 11/11 (100%) | 10/10 (100%) |
| **Gemini Web (`Neon`)** | 49/50 | 98.0% | 16/16 (100%) | 13/13 (100%) | 11/11 (100%) | 9/10 (90.0%) |
| **Microsoft Copilot (`Automático`)** | 46/50 | 92.0% | 14/16 (87.5%) | 13/13 (100%) | 10/11 (90.9%) | 9/10 (90.0%) |
| **ChatGPT Web (`auto: gpt-6/mini`)** | 42/50 | 84.0% | 15/16 (93.8%) | 13/13 (100%) | 11/11 (100%) | **3/10 (30.0%)** |

## Estructura (Semana 1 — Validación & Benchmark)

```text
cpg-labelcheck/                    # (Repositorio remoto histórico; paquete Python: cpg_rulecheck)
├── scripts/
│   ├── fetch_raw.py           # Descarga oficial eCFR Title 21 + USDA Foundation Foods JSON + manifest.json (SHA-256)
│   └── normalize_preview.py   # Construye snapshot inicial SQLite y valida estructura real
├── bench/
│   ├── cases.jsonl            # 50 casos verificados con ground truth regulatorio exacto
│   ├── run_benchmark.py       # Runner determinístico y generador de bench/report.md
│   └── report.md              # Scoreboard comparativo (motor determinístico vs. LLMs)
├── landing/
│   └── index.html             # Landing estática de 1 página para Cloudflare Pages ($0)
├── src/cpg_rulecheck/engine/  # Motor determinístico mínimo (0% LLMs: §101.9, §101.12, Part 700, USDA)
├── tests/                     # Tests unitarios y de regresión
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

Para sumar LLMs frontera al comparativo en `bench/report.md`:

```powershell
# Con API key (en .env o variable de entorno):
python bench/run_benchmark.py --mode llm --provider openai --model gpt-4o-mini --report
python bench/run_benchmark.py --mode llm --provider gemini --model gemini-2.5-flash --report

# Sin API key ($0, copiando y pegando en chat web):
python bench/run_benchmark.py --export-pack
```
