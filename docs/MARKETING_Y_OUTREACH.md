# Playbook de Marketing, Canales Agénticos y Outbound — CPG-RuleCheck

> Investigación en vivo realizada el `2026-12-22` por el equipo de agentes (*Competencia & Precios*, *Nicho & Distribución Agéntica*, y *Copywriting B2B/B2D*) alineada a [CONTEXTO_PROYECTO.md](CONTEXTO_PROYECTO.md) y [bench/report.md](../bench/report.md).

---

## 1. Alertas Estratégicas Críticas (Antes de Escalar)

1. **Rebrand ejecutado: `CPG-LabelCheck` &rarr; `CPG-RuleCheck` (evita colisión con Registrar Corp):**
   - **Hallazgo:** `registrarcorp.com` ya comercializa un servicio insignia llamado **`LabelCheck`** (junto a `LabelComply`).
   - **Decisión ejecutada (2026-12-22):** Rebrandeamos la empresa, el paquete Python (`cpg_rulecheck`), el reporte benchmark, la landing (`/llms.txt` incluido) y los guiones de outreach a **`CPG-RuleCheck`** (cero colisión en compliance US FDA/USDA/cosméticos; `EMSA RuleCheck` es marítimo UE y `rulecheck.io` es ciberseguridad). Las URLs técnicas actuales (`paaherre/cpg-labelcheck` y `cpg-labelcheck.paaherre.workers.dev`) permanecen activas mientras no se renombren en los dashboards de GitHub y Cloudflare.
2. **Ya existen entrantes MCP/IA en el nicho:**
   - **NutriMkr** (`nutrimkr.com` / `mcp.nutrimkr.com/mcp`): servidor Streamable HTTP MCP **100% gratuito sin auth** con 17 tools (`101.9`, `101.36`, `101.12`, `Prop 65`). *Brecha:* sin API REST comercial con SLA, sin motor de formulación cruda desde USDA FDC por receta y sin cobertura verificada de `21 CFR Part 700` Subpart B cosméticos.
   - **DTCShield** (`dtcshield.com`): **$49/mo** (Paddle MoR + MCP), enfocado en marcas Shopify DTC (filtros Meta/FTC, Warning Letters, `101.36/101.9`).
   - **Inlet** (`inlet.run`): API REST (`api.inlet.run`) + 24+ MCP tools para cosméticos (MoCRA, EU) y F&B (Starter 100 checks/mes, Growth 1.000 checks/mes + API; precios USD no publicados).
3. **Dónde sigue intacto nuestro hueco diferenciador:**
   - Las **APIs para devs** (`USDA FDC` gratis, `Edamam` `$29–$299+/mo`, `Spoonacular` `$29–$149/mo`, `Nutritionix` quote-only) devuelven **floats sin redondear** y **cero lógica regulatoria** (`§101.9`, `§101.12` o `Part 700`).
   - El **SaaS tradicional** (`ESHA Genesis` `~$10k–$40k+/yr`, `NutriCalc` `$6k–$12k/site/yr`, `LabelCalc` `~$3,250/yr`, `MenuSano` / `Food Label Maker` API solo en Enterprise) es caro, solo alimentos (sin cosméticos Part 700) y sin MCP. `ReciPal` (`$29/receta`, `$59–$129/mo`) tiene REST API pero es solo alimentos y sin MCP ni auditoría Part 700.
   - **Diferencial único de CPG-RuleCheck:** unificar **cálculo receta-a-panel sobre USDA FDC crudo + `21 CFR §101.9` / `§101.12` + `21 CFR Part 700` cosméticos + citas CFR exactas + benchmark MIT reproducible (`50/50` en `0.14–0.164 ms` vs. `30%` de ChatGPT en paneles USDA)** + **foso de datos por ingesta manual controlada (datasets WAF/sin API limpia)**:
     - **California OEHHA Prop 65** (CSV detrás de Incapsula: descarga manual asistida por el fundador, `sha256` en `manifest.json`, conversión determinística `ppm -> ug/day` contra NSRL/MADL).
     - **EU CosIng Annexes** (Anexos II–VI de sustancias prohibidas/restringidas en cosméticos para marcas con ventas US + UE).
     - **21 CFR Part 73 Color Additives** y **FDA Import Refusals (OASIS)** (descarga manual periódica e ingesta Blue-Green sin scraping ni evasión anti-bot).
     - **`21 CFR §101.36` Supplement Facts** (sección ya presente en nuestro XML crudo de Part 101 para Fase 2).

---

## 2. "¿Los Bots También Compran? ¿Cómo Llegamos a Ellos?" (Realidad 2025–2026)

### Veredicto sin humo
- **¿Compran solos con wallet autónoma hoy?** **No en B2B/B2D convencional** (los rails HTTP `402` como `x402` o Stripe `MPP` existen, pero siguen siendo nicho crypto/experimental y las empresas rechazan wallets sin límite por riesgo de *prompt injection* o loops de gasto).
- **Cómo ocurre la compra real hoy:** **Descubrimiento asistido por agente + compra humana con límites.**
  1. Un desarrollador o agente busca un MCP / API en catálogos oficiales.
  2. El **humano** (dev o QA lead) paga con tarjeta en **Polar.sh**, recibe su **License Key** y la inyecta como `Bearer` token en `.cursor/mcp.json`, `claude_desktop_config.json` o backend.

### Canales reales de descubrimiento (para Fase 2, apenas exista `/mcp`)
1. **Official MCP Registry (`registry.modelcontextprotocol.io`):** catálogo canónico (`server.json` + `mcp-publisher` CLI). Propaga automáticamente hacia **PulseMCP**.
2. **Glama.ai (`glama.ai/mcp/servers`):** rastrea repos/registros, evalúa calidad de schemas y seguridad.
3. **Smithery.ai (`mcp.smithery.run`):** registro + gateway remoto sin instalación local.
4. **SEP-2127 Server Cards:** exponer `server-card.json` en `/mcp/server-card` y `/.well-known/ai-catalog.json` junto al endpoint Streamable HTTP.
5. **En Semana 1 (`$0`):** mantener `README.md` y la landing ricos en citas exactas (`21 CFR §101.9`, `§101.12`, `Part 700`) y opcionalmente agregar `/llms.txt` en `landing/` para coding agents que inspeccionen el sitio (sin esperar tráfico SEO pasivo de `llms.txt`).
6. **Mes 5+:** adaptador en **Apify Store** (*Pay-Per-Event*, 80% rev share).

---

## 3. Top 2 Sub-Nichos para los Primeros 25 Contactos (Semana 1)

> **Por qué NO empezar por cold outreach a fundadores CPG no-técnicos:** esperan un generador visual de etiquetas PDF/PNG listas para imprenta (como ReciPal o Food Label Maker), algo que `v0.1` no hace. Conviene atacarlos solo vía posts inbound gratuitos (Startup CPG Slack / Reddit), y enfocar los **25 mensajes salientes** en los 2 segmentos que valoran **matemática auditable y API/JSON hoy mismo**.

### Track A (13–15 leads) — Consultores Regulatorios Fraccionales FDA / Cosméticos y QA Leads de Co-Packers (EE.UU.)
- **Por qué convierten rápido:** cobran `$75–$150/hr`, odian pagar `$10k–$40k/yr` por ESHA Genesis, ya trabajan con diseñadores aparte (no nos piden PDFs) y necesitan verificar 5–30 SKUs/mes sin errores de redondeo ni alucinaciones de LLMs.
- **Dónde encontrarlos:**
  - LinkedIn Boolean: `"Food Labeling Consultant" AND "FDA" AND "USA"`, `"Regulatory Compliance Specialist" AND "Food and Beverage" AND "Label Review"`, `("21 CFR" OR "MoCRA") AND ("Cosmetic" OR "Food") AND ("Fractional" OR "Consultant" OR "QA")`
  - Directorios: `foodconsultants.com`, `startupcpg.com` (Product Developer Directory), `sdran.org`, `ift.org` (CFS), `independentbeauty.org`, `scconline.org` (Industry Provider Directory → *Consultants*), `partnerslate.com` (co-manufacturers).

### Track B (10–12 leads) — Devs Food-Tech, Apps de Nutrición en Shopify, SaaS de Recetas y Builders MCP (EE.UU.)
- **Por qué convierten rápido:** sufren directamente que `USDA FDC / Edamam / Spoonacular` devuelvan floats crudos sin reglas FDA, entienden al instante el benchmark `50/50 (0.14 ms)` vs `30%` de ChatGPT y son compradores naturales del pack `$29` + Fase 2 REST/`/mcp`.
- **Dónde encontrarlos:**
  - GitHub: autores/contribuyentes de `mazycc/fda-nutrition-facts-mcp`, `FelipeAdachi/mcp-food-data-central`, `zen-apps/mcp-nutrition-tools`, `deadletterq/mcp-opennutrition` y repos que consulten `FoodData Central` o `21 CFR 101`.
  - Shopify App Store (`apps.shopify.com`): emails públicos de soporte/dev en apps de Nutrition Facts (`KL - Nutrition Facts Label`, `NutritionFactsKit`, `It's Got: Nutrition Facts`, `Product Details & Facts Pro`).
  - LinkedIn: `("Recipe" OR "Nutrition" OR "Formulation") AND ("API" OR "SaaS") AND ("Food" OR "CPG") AND ("Founder" OR "CTO")`.

---

## 4. Guion Cronometrado para Microsoft Clipchamp TTS + Grabación de Pantalla (78s — Publicado)

> **Video publicado en Loom (`78.76s`):** https://www.loom.com/share/fff2ff1f98014d54b3c4678b6839898a

- **Configuración usada en Clipchamp:** Voz `English (United States)` — `Andrew` (`1.0x`), **142 palabras** sin símbolos (`§`, `%`, `/`) para pronunciación fluida.

### Texto continuo listo para pegar en Clipchamp Text-to-Speech

```text
Frontier AI models still fail basic FDA nutrition and cosmetic math. Meet CPG RuleCheck, a deterministic regulatory engine. We tested ChatGPT, Copilot, and Gemini across fifty FDA and USDA cases. ChatGPT scored thirty percent on USDA panels, while our engine passed all fifty. In Tab one, almond milk potassium is 1.57 percent daily value. All three LLMs rounded up to 2 percent, breaking 21 CFR section 101.9, which mandates zero. In Tab two, Copilot missed soluble fiber calories by ten. In Tab three, overnight oats, ChatGPT missed three micronutrients by skipping unrounded sums and FDA three-tier rounding. CPG RuleCheck runs pure Python in 0.14 milliseconds over 62 CFR sections, including section 101.12 and Part 700 cosmetics, plus 424 USDA foods. The 50-case benchmark is MIT open source on GitHub. Request a free three-SKU audit today, or join our hosted API and MCP waitlist.
```

### Coreografía de pantalla + subtítulos para viewers sin audio (`https://cpg-labelcheck.paaherre.workers.dev/`)

| Tiempo | Acción en Navegador | Subtítulo / Rótulo en Pantalla |
| :--- | :--- | :--- |
| **00:00–00:09** | Hero superior + barrido suave por los 4 KPIs (`50/50`, `3/10 (30%)`, `0.14 ms`, `62 + 424`). | **AI hallucinates FDA label math. CPG-RuleCheck doesn't.** (`50/50` · `0.14 ms` · `0% LLMs`) |
| **00:09–00:21** | Clic en `Benchmark` (`#benchmark`). Marcar fila roja de ChatGPT (`3/10 (30.0%)`) y subir a fila verde `CPG-RuleCheck` (`50/50`). | **ChatGPT Web: 3/10 (30%) on USDA Panels \| Copilot: 92% \| Gemini: 98% \| Ours: 50/50 (100%)** |
| **00:21–00:33** | Scroll a `#explorer` (**Tab 1: Almond Milk** activa). Señalar `"potassium_dv_pct": 2` vs. `"potassium_dv_pct": 0`. | **Tab 1: Almond Milk (`1.57%` K) — All 3 LLMs broke `21 CFR §101.9` (`<2% → 0%`)** |
| **00:33–00:44** | `00:33` Clic **Tab 2** (`90` vs `100` kcal). `00:38` Clic **Tab 3** (`11/34/7` vs `10/35/15/6`). | **Tab 2: Copilot `-10 kcal` (soluble fiber) \| Tab 3: ChatGPT missed 3 %DVs (`2%/5%/10%` tiers)** |
| **00:44–00:54** | Clic en `Rules & Sources` (`#coverage`), mostrando `Nutrition & Claims` (`§101.9`, `§101.12`, `424` USDA foods) + `Part 700`. | **Live Core v0.1: `62` CFR sections (`§101.9`, `§101.12`, `Part 700`) + `424` USDA Foods** |
| **00:54–01:03** | Scroll a `#pricing` / `#waitlist` (`Request Check`) y vista final al repo MIT `github.com/paaherre/cpg-labelcheck`. | **Live Today: MIT Benchmark + Free 24h 3-SKU Audit \| Phase 2: Hosted API & `/mcp`** |

---

## 5. Secuencias de Outbound (Track A y Track B)

### Track A — Consultores FDA / QA Co-Packers

**LinkedIn DM (355 caracteres):**
> Hi [Name] — saw your FDA labeling work at [Company]. I tested ChatGPT, Copilot & Gemini across 50 FDA/USDA cases (21 CFR §101.9, §101.12, Part 700): ChatGPT scored 30% (3/10) on nutrition panels. Our Python core scored 50/50 in 0.14 ms. Happy to run 3 SKUs free (24h, raw USDA math + CFR citations) if helpful: https://cpg-labelcheck.paaherre.workers.dev/

**Cold Email (Subject: `30% LLM accuracy on FDA nutrition panels (50-case MIT benchmark)`):**
> Hi [Name],
>
> If your team uses AI assistants—or $3k–$40k/yr suites—for label checks, we benchmarked 50 cases across 21 CFR §101.9, §101.12, Part 700 cosmetics, and USDA Foundation Foods.
>
> Even with per-100 g USDA data in the prompt, ChatGPT Web scored 3/10 (30%) on nutrition panels (missing <2% zeroing and 2/5/10% DV rounding), while Copilot missed soluble fiber calories and Part 700 exemptions.
>
> Our deterministic Python core passes 50/50 (0.14 ms/case) over SHA-256 official snapshots:
> - Benchmark & MIT repo: https://github.com/paaherre/cpg-labelcheck
> - Interactive failures: https://cpg-labelcheck.paaherre.workers.dev/
>
> No PDF artwork bloat—just audit-grade math and CFR citations. Reply with 3 SKUs (food or cosmetic) for a free 24-hour check.
>
> Best,
> [Your Name]

**Follow-up (4 días después):**
> Hi [Name],
>
> Quick bump on this in case you're reviewing formulas this week. The 4-tab failure explorer here takes 30 seconds to skim (Tab 1 shows where Gemini, Copilot, and ChatGPT all failed the `<2%` potassium rule under `21 CFR §101.9(c)(8)(iii)`):
> https://cpg-labelcheck.paaherre.workers.dev/#explorer
>
> If you'd like a second pair of deterministic eyes on 3 food or cosmetic SKUs—no software setup, no sales call, 24h turnaround—just hit reply.
>
> Best,
> [Your Name]

---

### Track B — Devs Food-Tech / Shopify Apps / MCP Builders

**LinkedIn / GitHub DM (390 caracteres):**
> Hey [Name] — saw [App]. USDA FDC/Edamam/Spoonacular return raw floats without 21 CFR §101.9 rounding or §101.12 RACC logic, and ChatGPT scored 3/10 on our USDA panel benchmark. I open-sourced a deterministic Python core (50/50 in 0.14 ms; USDA recipe-to-panel + Part 700) ahead of our hosted API & /mcp: https://github.com/paaherre/cpg-labelcheck — how are you handling FDA rounding today?

**Cold Email (Subject: `Deterministic 21 CFR rounding & USDA recipe math (MIT core + /mcp roadmap)`):**
> Hi [Name],
>
> Building [App], you know USDA FDC, Edamam, Nutritionix & Spoonacular return raw floats with zero 21 CFR §101.9/§101.12 logic, while legacy suites cost $3k–$40k/yr (food-only, enterprise-gated). Meanwhile, ChatGPT scored 3/10 (30%) on our USDA panel benchmark.
>
> I open-sourced CPG-RuleCheck's MIT Python core (50/50 in 0.14 ms)—combining raw USDA recipe-to-panel math, §101.9/§101.12, Part 700 cosmetics, and SHA-256 snapshot citations:
> - Code & bench: https://github.com/paaherre/cpg-labelcheck
> - Live failures: https://cpg-labelcheck.paaherre.workers.dev/
>
> Phase 2 adds a stateless FastAPI + /mcp gateway ($29 founding pack / $79/mo; Prop 65 next). Want to test 3 recipes free or join early API access?
>
> Best,
> [Your Name]

**Follow-up (4 días después):**
> Hey [Name],
>
> Following up briefly—if your users build multi-ingredient recipes, **Tab 3** (`Overnight Oats SKU`) on the landing page shows the exact bug we see in most LLM/float pipelines: rounding per ingredient instead of summing unrounded USDA FDC rows first, then applying FDA's `2% / 5% / 10%` tiers:
> https://cpg-labelcheck.paaherre.workers.dev/#explorer
>
> You can inspect the MIT rules in Python today (`bench/run_benchmark.py`), or send 3 JSON/recipe inputs if you want us to run a free deterministic diff against your current output.
>
> Best,
> [Your Name]

---

## 6. Ajustes a `landing/index.html` y `/llms.txt` [COMPLETADO 2026-12-22]

1. **[COMPLETADO] Corregir texto de Suplementos en `#waitlist`:** actualizado a *"Conventional Food, Cosmetics, or AI Agents / MCP — Supplements §101.36 & Prop 65 on roadmap"*.
2. **[COMPLETADO] Sección `"Why Existing Tools Break"` (`#why`):** agregadas 3 tarjetas comparando LLMs generalistas vs. APIs de nutrición sin lógica CFR vs. nuestro foso de snapshots SHA-256 (incluyendo datasets manuales/WAF).
3. **[COMPLETADO] Desambiguación de nombre / formato de entrega:** rebrandeado a **CPG-RuleCheck** y aclarado *"engine verdicts, not PDF artwork"*.
4. **[COMPLETADO] Enlace directo a `bench/report.md` + `Microsoft Copilot (Auto)` + `landing/llms.txt`:** añadidos en landing para humanos y agentes de código.
