# CPG-LabelCheck

Gateway determinístico (REST API + Remote MCP) de cumplimiento regulatorio y nutricional para marcas CPG, alimentos, suplementos y cosméticos en EE.UU. (**21 CFR §101.9 / §101.12 / Part 700**, **USDA FoodData Central**, y futuras capas Prop 65 / FDA Import Refusals).

## Estructura (Semana 1 — Validación & Benchmark)

```text
cpg-labelcheck/
├── scripts/
│   ├── fetch_raw.py           # Descarga oficial eCFR Title 21 + USDA Foundation Foods JSON + manifest.json (SHA-256)
│   └── normalize_preview.py   # Construye snapshot inicial SQLite y valida estructura real
├── bench/
│   ├── cases.jsonl            # 50 casos verificados con ground truth regulatorio exacto
│   ├── run_benchmark.py       # Runner determinístico y generador de bench/report.md
│   └── report.md              # Scoreboard comparativo (motor determinístico vs. LLMs)
├── landing/
│   └── index.html             # Landing estática de 1 página para Cloudflare Pages ($0)
├── src/cpg_labelcheck/engine/ # Motor determinístico mínimo (0% LLMs: §101.9, §101.12, Part 700, USDA)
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
