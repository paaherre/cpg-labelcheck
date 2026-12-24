# Contexto del Proyecto — CPG-RuleCheck

> Archivo de continuidad para trabajar desde **Antigravity IDE** o **Antigravity App** sin perder decisiones previas.

---

## 1. Decisiones Estratégicas Acordadas
* **Nombre / Marca:** `CPG-RuleCheck` (paquete Python `cpg_rulecheck`; carpeta local histórica `C:\reposD\cpg-labelcheck` y URLs actuales `github.com/paaherre/cpg-labelcheck` / `cpg-labelcheck.paaherre.workers.dev` activas hasta renombrar repo y Worker en dashboards).
* **Validación de marca (2026-12-22):** Rebrand desde `CPG-LabelCheck` para evitar colisión comercial con *LabelCheck* de Registrar Corp. Búsqueda web confirmó **cero colisión** de `CPG-RuleCheck` / `RuleCheck` en cumplimiento US FDA/USDA/cosméticos (`EMSA RuleCheck` es marítimo UE; `rulecheck.io` es ciberseguridad).
* **Nicho elegido (Nicho #1):** **Cumplimiento regulatorio y nutricional determinístico para CPG, Alimentos, Suplementos y Cosméticos en EE.UU.** (en inglés, B2B/B2D en USD).
* **Por qué este nicho:**
  * Los LLMs probabilísticos fallan en matemáticas de redondeo FDA (`21 CFR §101.9`), tamaños de porción RACC (`21 CFR §101.12`), conversión `ppm → µg/day` y sinónimos en California Prop 65, y listas de cosméticos prohibidos (`21 CFR Part 700`).
  * Un error cuesta multas/acuerdos de **USD 20.000–50.000+** (Prop 65) o rechazos en frontera FDA.
  * No hay hoy una API/MCP *dev-first* self-serve unificando estas reglas en el tramo **USD 49–129/mes** (o packs prepago de USD 29).
* **Meta financiera:** **USD 1.200–1.800/mes netos** (~17–25 cuentas B2B pagas), compatible con **12–15 hs/semana** (noches y fines de semana, fuera del horario laboral **09:00–18:00 hs L–V**).
* **Firewall laboral:** Cero relación con banca, finanzas o pagos locales; desarrollo 100% fuera de horario de oficina y en equipo personal.
* **Arquitectura elegida:** **Thin-Slice Deterministic Gateway** (`FastAPI` + `FastMCP` Streamable HTTP `stateless_http=True` + snapshot `SQLite`/`DuckDB` inmutable *read-only* con actualización nocturna **Blue-Green** en GitHub Actions).
* **Estrategia de monetización y cobro:** **Polar.sh** (Merchant of Record, soporte oficial a Argentina vía Stripe Connect Express, License Keys nativas). En **Mes 5+**, si el núcleo ya validó tracción directa, se suma un adaptador fino en **Apify Store** (*"1 Motor, 2 Grifos"*) leyendo el mismo snapshot.

---

## 2. Estado Actual (Semana 1 — Validación / "Fake Door" con \$0 en Servidores)

### Lo que YA está hecho y verificado en vivo (`2026-12-24`, commit `353e623`)
* Proyecto en `C:\reposD\cpg-labelcheck` (`CPG-RuleCheck`, MIT, GitHub Actions CI verde).
* [scripts/fetch_raw.py](file:///C:/reposD/cpg-labelcheck/scripts/fetch_raw.py) y [scripts/normalize_preview.py](file:///C:/reposD/cpg-labelcheck/scripts/normalize_preview.py) ejecutados en vivo sobre fuentes SHA-256 verificadas (`manifest_sha256: bb523d7284521f7f...`):
  * **eCFR Title 21** (vigente al `2026-12-22`): **`280` secciones** en `cfr_sections` (`50` Part 101, `12` Part 700, `129` Part 73, `89` Part 74) + **`218` colorantes** estructurados en `color_additives`.
  * **California OEHHA Prop 65 (descarga manual asistida en Chrome):** `p65chemicalslist.csv` + `Proposition_65_NSRLs_MADLs_nolinks.xlsx` ingeridos con **`1.015` filas químicas** (`25` deslistados) y **`356` umbrales Safe Harbor** (`NSRL`/`MADL`).
  * **USDA FoodData Central Foundation Foods** (`2026-10-29`): **`424` alimentos** y **`22.138` filas de nutrientes** en `data/snapshot_preview.sqlite` (*read-only*).
* `src/cpg_rulecheck/`: **7 módulos determinísticos (`0%` LLMs)** + CLI unificada (`cli.py` + `auditor.py`):
  * `fda_rounding.py` (`21 CFR §101.9`), `racc.py` (`§101.12`), `supplements.py` (`§101.36`), `allergens.py` (Big 9 FALCPA / FASTER Act + Guía FDA 5.ª Ed. Ene 2025), `cosmetics.py` (`Part 700`), `color_additives.py` (`Parts 73 & 74`), `prop65.py` (CA OEHHA `NSRL/MADL` + injunctions 2025), y `usda.py`.
* [bench/cases.jsonl](file:///C:/reposD/cpg-labelcheck/bench/cases.jsonl): **50 casos** pasando **`50/50 (100%)`** en **`0,141 ms/caso`**, evaluado vs 3 LLMs web (`Gemini Web Neon` 98%, `Copilot Web Auto` 92%, `ChatGPT Web auto` 84% / 30% USDA).
* [tests/](file:///C:/reposD/cpg-labelcheck/tests/): `pytest -v` pasando (**66 passed** con fixtures herméticos + validación sobre snapshot vivo) y ejemplos reales en `examples/`.
* Landing + `/llms.txt` en `https://cpg-labelcheck.paaherre.workers.dev/` (`HTTP 200`, formulario Formspree `xbgyzvje` verificado) y Video Loom de **78s** (`https://www.loom.com/share/fff2ff1f98014d54b3c4678b6839898a`).
* **Foso por Descarga Manual Asistida:** CA Prop 65 ya está **Live** en SQLite y motor. Quedan para próximas capas manuales/WAF **EU CosIng Annexes** y **FDA Import Refusals (OASIS)**.

---

## 3. Próximos Pasos Inmediatos (Para Continuar en Antigravity IDE)

1. **Semana 1 (Cierre — \$0 en servidores):**
   * Envío de prueba en Formspree (`https://cpg-labelcheck.paaherre.workers.dev/`) **validado con éxito** y video walkthrough de **78s publicado en Loom** (`https://www.loom.com/share/fff2ff1f98014d54b3c4678b6839898a`).
   * **Kill Switch Día 7 (Post-Fiestas — 4–5 de enero):** Batch 1 (`7` mails) enviado el `23/12` (incl. OOO vacaciones `#11` y `#15` corregido a `hello@qualityfoodconsultancy.com`); dejar programados los **9 borradores listos** en Gmail + contactos **`#13` y `#17–#25`** (GitHub/MCP) para salir el **4–5 de enero** y validar señales reales (`>=3` respuestas interesadas o `>=1` intención de pre-orden) antes de construir backend en producción (`FastAPI` + `FastMCP /mcp` + `Polar.sh`).
2. **Semanas 2–3 (Solo tras validar Semana 1):**
   * `src/engine/`, `src/api/` (FastAPI + Polar License Key), `src/mcp_server/` (FastMCP `/mcp` con `stateless_http=True` + *Loop Circuit Breaker*), `tests/regression/` (200+ tests) y **Kill Switch Día 21**.
3. **Ritmo Semanal Agendado en Google Calendar (~13 hs/sem):**
   * Lunes `19:30–21:00` (Triage & Orquestación) · Martes `19:30–21:30` (Outbound & Looms) · Miércoles libre · Jueves `19:30–21:30` (Review & Deploy) · Viernes libre · Sábado `09:30–13:30` (Deep Work) · Domingo `10:00–13:30` (KPIs & Kill Switch).
