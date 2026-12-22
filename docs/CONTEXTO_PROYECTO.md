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

### Lo que YA está hecho y verificado en vivo (`2026-12-21`)
* Proyecto creado en `C:\reposD\cpg-labelcheck`.
* [scripts/fetch_raw.py](file:///C:/reposD/cpg-labelcheck/scripts/fetch_raw.py) ejecutado en vivo con éxito:
  * **eCFR Title 21** (vigente al `2026-12-18`, última enmienda `2026-12-17`): Part 101 (`798.627` bytes XML) y Part 700 (`38.197` bytes XML).
  * **USDA FoodData Central Foundation Foods JSON** (`2026-10-29`, `696.866` bytes ZIP).
  * Manifest generado con hashes SHA-256 en `data/raw/manifest.json`.
* [scripts/normalize_preview.py](file:///C:/reposD/cpg-labelcheck/scripts/normalize_preview.py) ejecutado:
  * Snapshot inicial `data/snapshot_preview.sqlite` construido con **62 secciones CFR** (50 Part 101 + 12 Part 700), **424 alimentos USDA** y **22.138 filas de nutrientes** (valores por 100 g en `foodNutrients`).
* [bench/cases.jsonl](file:///C:/reposD/cpg-labelcheck/bench/cases.jsonl): ampliado a **50 casos reales** (`16` §101.9, `13` §101.12, `11` Part 700, `10` paneles USDA reales).
* `src/cpg_rulecheck/engine/`: motor determinístico mínimo (0% LLMs) pasando **50/50 (100%)** en `0.14–0.164 ms/caso`.
* [bench/run_benchmark.py](file:///C:/reposD/cpg-labelcheck/bench/run_benchmark.py) y [bench/report.md](file:///C:/reposD/cpg-labelcheck/bench/report.md): evaluado en vivo contra 3 LLMs web (`Gemini Web Neon` 98.0%, `Copilot Web Auto` 92.0%, `ChatGPT Web auto` 84.0% / 30.0% en paneles USDA).
* [tests/](file:///C:/reposD/cpg-labelcheck/tests/): `pytest -v` pasando (**54 passed**).
* Git inicializado en `main` con licencia MIT, remoto público en `https://github.com/paaherre/cpg-labelcheck`, CI verde en GitHub Actions, landing rebrandeada a **CPG-RuleCheck** + `/llms.txt` en `https://cpg-labelcheck.paaherre.workers.dev/` con captura de leads Formspree (`xbgyzvje`) **verificada con envío real**, y documento ejecutivo [docs/CPG-RuleCheck_Informe_Proyecto.pdf](file:///C:/reposD/cpg-labelcheck/docs/CPG-RuleCheck_Informe_Proyecto.pdf).
* **Foso de Datos por Descarga Manual Asistida (WAF/Manual Catalogs):** `oehha.ca.gov` (California Prop 65) devolvió bloqueo anti-bot Incapsula en HTTP crudo; no automatizamos evasión WAF. Lo convertimos en ventaja competitiva: el fundador descarga manualmente (cuando se actualizan o de forma periódica) datasets oficiales detrás de WAF o sin API limpia — **OEHHA Prop 65 CSV**, **EU CosIng Annexes**, **21 CFR Part 73 Color Additives** y **FDA Import Refusals (OASIS)** — y los ingiere con `sha256` + `manifest.json` hacia snapshots SQLite Blue-Green de solo lectura. (Además, `21 CFR §101.36` suplementos ya está descargado en el XML crudo de Part 101 listo para Fase 2).

---

## 3. Próximos Pasos Inmediatos (Para Continuar en Antigravity IDE)

1. **Semana 1 (Cierre — \$0 en servidores):**
   * Envío de prueba en Formspree (`https://cpg-labelcheck.paaherre.workers.dev/`) **validado con éxito** y video walkthrough de **78s publicado en Loom** (`https://www.loom.com/share/fff2ff1f98014d54b3c4678b6839898a`).
   * **Kill Switch Día 7:** enviar **25 mensajes outbound personalizados** con el Loom y [docs/OUTBOUND_25_LEADS.md](file:///C:/reposD/cpg-labelcheck/docs/OUTBOUND_25_LEADS.md) (playbook en [docs/MARKETING_Y_OUTREACH.md](file:///C:/reposD/cpg-labelcheck/docs/MARKETING_Y_OUTREACH.md)) para validar señales reales (`>=3` respuestas interesadas o `>=1` intención de pre-orden) antes de construir backend en producción o crear checkout Polar.sh.
2. **Semanas 2–3 (Solo tras validar Semana 1):**
   * `src/engine/`, `src/api/` (FastAPI + Polar License Key), `src/mcp_server/` (FastMCP `/mcp` con `stateless_http=True` + *Loop Circuit Breaker*), `tests/regression/` (200+ tests) y **Kill Switch Día 21**.
3. **Ritmo Semanal Agendado en Google Calendar (~13 hs/sem):**
   * Lunes `19:30–21:00` (Triage & Orquestación) · Martes `19:30–21:30` (Outbound & Looms) · Miércoles libre · Jueves `19:30–21:30` (Review & Deploy) · Viernes libre · Sábado `09:30–13:30` (Deep Work) · Domingo `10:00–13:30` (KPIs & Kill Switch).
