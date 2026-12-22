# Guía de Ejecución — Cierre de Semana 1 ($0 en Servidores)

> Checklist operativo para publicar el repo, desplegar la landing, validar Polar.sh y ejecutar los 25 Looms del **Gate / Kill Switch Día 7** fuera de horario laboral (`09:00–18:00 hs L–V`).

---

## 1. Repo en GitHub (`paaherre/cpg-labelcheck` -> marca **CPG-RuleCheck**)

*(Nota: el repositorio y Worker mantienen el slug histórico `cpg-labelcheck` para no romper URLs activas ni el deploy de Cloudflare; **no cambiar `"name"` en `wrangler.jsonc`** sin renombrar antes el proyecto en Cloudflare Dashboard).*

El repositorio remoto ya fue creado en `https://github.com/paaherre/cpg-labelcheck.git` y configurado como `origin`. Si `git push` desde terminal pide autenticación interactiva:

- **Opción recomendada (IDE):** abrir el panel de **Source Control** (`Ctrl+Shift+G`) y hacer clic en **Publish Branch / Sync Changes**.
- **Opción terminal interactiva:**
  ```powershell
  git push -u origin main
  ```
  *(Completar el pop-up único de Git Credential Manager en el navegador.)*

---

## 2. Captura de leads (Formspree) + Deploy de `landing/` en Cloudflare ($0)

1. **Formspree conectado:** [landing/index.html](file:///C:/reposD/cpg-labelcheck/landing/index.html) envía leads vía `fetch` JSON a `https://formspree.io/f/xbgyzvje` (recordar dejar desactivado reCAPTCHA en Formspree → *Settings* si se usan envíos AJAX JSON).
2. **Deploy desde Cloudflare Workers & Pages (flujo actual `npx wrangler deploy`):**
   - [wrangler.jsonc](file:///C:/reposD/cpg-labelcheck/wrangler.jsonc) en la raíz ya apunta `assets.directory` a `./landing`.
   - En Cloudflare **Set up your application** (`paaherre/cpg-labelcheck`):
     - **Project name:** `cpg-labelcheck`
     - **Build command:** *(vacío)*
     - **Deploy command:** `npx wrangler deploy`
     - **Preview command:** `npx wrangler preview`
   - Clic en **Deploy**. *(Alternativa clásica Pages: volver atrás a la pantalla Create y entrar por el enlace inferior "Looking to deploy Pages? Get started" con output directory `landing`.)*
3. URL pública activa: `https://cpg-labelcheck.paaherre.workers.dev/` — probar el envío real del formulario `#waitlist` (revisar en Formspree → *Settings* que reCAPTCHA esté desactivado) y las 4 pestañas del explorador de fallos.

---

## 3. Checkout de prueba en Polar.sh ($0 fijo + payout a Argentina)

1. Crear producto **"CPG-RuleCheck — Prepaid Dev Pack"** (`$29` pago único) y producto **"CPG / Agent Team"** (`$79/mes` suscripción).
2. Completar onboarding de payout vía **Stripe Connect Express** (Argentina) en Polar.sh y validar un checkout de prueba / modo sandbox o cupón 100% de prueba.
3. Copiar los dos URLs de checkout y pegarlos en `landing/index.html`:
   ```javascript
   const POLAR_PREPAID_URL = "https://buy.polar.sh/...";
   const POLAR_TEAM_URL = "https://buy.polar.sh/...";
   ```
4. Hacer `git commit` + `git push` para que Cloudflare Pages actualice automáticamente.

---

## 4. Script para los 25 Looms de 90 segundos (en inglés)

### A quién enviar (25 prospectos en LinkedIn / email / IndieHackers / GitHub)
- Fundadores técnicos, QA/Regulatory managers o consultores de etiquetas de marcas **CPG / suplementos / snacks / cosméticos** en EE.UU. (1–50 empleados).
- Builders de agentes AI / MCP para e-commerce o formulación de alimentos.

### Estructura del Loom (90s exactos)
1. **0:00–0:20 (Hook con su producto):** *"Hey [Name], I noticed [Brand] sells [SKU type] in the US — quick 90-second benchmark I ran on FDA Nutrition Facts & 21 CFR checks that might save your team a labeling rework."*
2. **0:20–0:55 (Prueba en vivo — mostrar `bench/report.md` o `landing/index.html`):**
   - Mostrar que **ChatGPT Web acertó solo 3/10 (30%)** en cálculos reales de paneles nutricionales USDA (`21 CFR §101.9` regla `2% / 5% / 10%` y `<2% -> 0%`).
   - Mostrar que **los 3 LLMs web** (Gemini, Copilot y ChatGPT) fallaron en el potasio de leche de almendras (`1.57% -> 2%` en lugar de `0%`), y Copilot falló por `10 kcal` en fibra soluble Atwater y en la exención de cloroformo residual (`21 CFR §700.18(b)`).
3. **0:55–1:20 (Motor determinístico):**
   - Mostrar la terminal corriendo `python bench/run_benchmark.py`: **50/50 (100.0%)** en `0.15 ms/caso`, 0% LLMs, respaldado por XML oficial de eCFR Title 21 + USDA FoodData Central.
4. **1:20–1:30 (CTA sin fricción):**
   - *"Our benchmark is MIT open source on GitHub, and we're onboarding 10 founding brands/devs on a $29 prepaid API/MCP pack. Happy to run 3 of your SKUs free so you can compare against your current label — worth a quick look?"*

### Mensaje corto de envío (LinkedIn / Email)
> Subject: Quick FDA 21 CFR check on [Brand] labels (90s Loom)
>
> Hey [Name] — I ran a 50-case FDA/USDA benchmark comparing ChatGPT, Copilot, and Gemini against a deterministic 21 CFR rules engine (`§101.9`, `§101.12`, `Part 700`). Even with exact USDA per-100g data in the prompt, ChatGPT scored **30% (3/10)** on Nutrition Facts panels (missing FDA's `<2%` and `2%/5%/10%` DV rounding tiers).
>
> Recorded a 78s walkthrough showing the failures + our open-source benchmark: https://www.loom.com/share/fff2ff1f98014d54b3c4678b6839898a
>
> Benchmark repo: https://github.com/paaherre/cpg-labelcheck | Early access: https://cpg-labelcheck.paaherre.workers.dev/
>
> Happy to run 3 of your SKUs through the deterministic check free if helpful.

---

## 5. Criterio de Decisión — Kill Switch Día 7
- **Avanzar a Semanas 2–3 (FastAPI + FastMCP `/mcp` + Polar License Keys):** al menos **3 respuestas interesadas** con SKUs/casos reales o **1+ pago/pre-orden** en Polar.sh tras los 25 Looms.
- **Pivotar ángulo o sub-nicho:** si tras 25 mensajes/videos hay `<2` respuestas, ajustar el gancho hacia el segmento que más pregunte (ej. **suplementos `§101.36` + Prop 65/CosIng por ingesta manual** o **MCP para agencias/consultoras regulatorias**).
