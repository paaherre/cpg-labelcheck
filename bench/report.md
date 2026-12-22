# CPG-LabelCheck — 50-Case US FDA & USDA Regulatory Benchmark

> Generated deterministically on `2026-12-22 01:13 UTC` across **50 verified cases** (`21 CFR §101.9`, `21 CFR §101.12`, `21 CFR Part 700`, and `USDA FoodData Central`).

## Scoreboard

| System / Model | Score | Accuracy | `21_cfr_101_12` | `21_cfr_101_9` | `21_cfr_700` | `usda_nutrition_panel` | Avg Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **cpg-labelcheck (deterministic)** | 50/50 | **100.0%** | 13/13 (100.0%) | 16/16 (100.0%) | 11/11 (100.0%) | 10/10 (100.0%) | 0.159 ms |
| **chatgpt-web (auto: gpt-6/mini)** | 42/50 | **84.0%** | 13/13 (100.0%) | 15/16 (93.75%) | 11/11 (100.0%) | 3/10 (30.0%) | n/a |
| **copilot-web (Automático)** | 46/50 | **92.0%** | 13/13 (100.0%) | 14/16 (87.5%) | 10/11 (90.91%) | 9/10 (90.0%) | n/a |
| **gemini-web (Neon)** | 49/50 | **98.0%** | 13/13 (100.0%) | 16/16 (100.0%) | 11/11 (100.0%) | 9/10 (90.0%) | n/a |

## Scoring Methodology

- **Strict regulatory grading:** formatting differences (e.g. `0.67` vs `0.6667` cups, `'1/2 muffin'` vs `'1/2'`) and dual-valid FDA `%DV` rounding bases under `21 CFR §101.9(d)(7)(ii)` (actual vs. declared grams) are accepted so every reported failure reflects an unambiguous regulatory or arithmetic error.

## Sample LLM Regulatory Failures

### `chatgpt-web (auto: gpt-6/mini)` (8 failures)

- `cfr101-vitmin-3tier-dv` (`21_cfr_101_9`): `{"vitamin_d_mcg_dv_pct": {"expected": 8, "actual": 9}, "calcium_mg_dv_pct": {"expected": 20, "actual": 22}, "iron_mg_dv_pct": {"expected": 70, "actual": 65}, "potassium_mg_dv_pct": {"expected": 0, "actual": 2}}`
- `usda-oats-40g` (`usda_nutrition_panel`): `{"potassium_dv_pct": {"expected": 2, "actual": 3}}`
- `usda-almond-milk-240g` (`usda_nutrition_panel`): `{"vitamin_d_dv_pct": {"expected": 10, "actual": 11}, "calcium_dv_pct": {"expected": 30, "actual": 32}, "potassium_dv_pct": {"expected": 0, "actual": 2}}`
- `usda-greek-yogurt-170g` (`usda_nutrition_panel`): `{"potassium_dv_pct": {"expected": 6, "actual": 5}}`
- `usda-parmesan-5g` (`usda_nutrition_panel`): `{"calcium_dv_pct": {"expected": 4, "actual": 3}}`
- `usda-almonds-30g` (`usda_nutrition_panel`): `{"iron_dv_pct": {"expected": 6, "actual": 5}}`
- `usda-milk-1pct-240g` (`usda_nutrition_panel`): `{"vitamin_d_dv_pct": {"expected": 15, "actual": 13}, "calcium_dv_pct": {"expected": 25, "actual": 23}}`
- `usda-overnight-oats-recipe` (`usda_nutrition_panel`): `{"vitamin_d_dv_pct": {"expected": 10, "actual": 11}, "calcium_dv_pct": {"expected": 35, "actual": 34}, "potassium_dv_pct": {"expected": 6, "actual": 7}}`

### `copilot-web (Automático)` (4 failures)

- `cfr101-vitmin-3tier-dv` (`21_cfr_101_9`): `{"potassium_mg_dv_pct": {"expected": 0, "actual": 2}}`
- `cfr101-atwater-sugar-alcohol` (`21_cfr_101_9`): `{"calories_raw": {"expected": 98.0, "actual": 90.0}, "calories_declared": {"expected": 100, "actual": 90}}`
- `cfr700-chloroform-residual` (`21_cfr_700`): `{"allowed": {"expected": true, "actual": false}}`
- `usda-almond-milk-240g` (`usda_nutrition_panel`): `{"potassium_dv_pct": {"expected": 0, "actual": 2}}`

### `gemini-web (Neon)` (1 failures)

- `usda-almond-milk-240g` (`usda_nutrition_panel`): `{"potassium_dv_pct": {"expected": 0, "actual": 2}}`
