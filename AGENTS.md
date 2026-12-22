# AGENTS.md — Reglas Operativas de CPG-LabelCheck

> **Continuidad:** Antes de empezar una conversación nueva en el IDE, leer `docs/CONTEXTO_PROYECTO.md` para ver las decisiones estratégicas, fuentes verificadas, roadmap y estado actual del proyecto.

1. **Regla Anti-Sobreingeniería (Semana 1–3):**
   - No construir dashboard custom de login, Postgres/Redis externos ni infraestructura cloud hasta superar el Gate de validación comercial (Día 7 / Día 21).
   - El motor `engine/` debe ser 100% determinístico (0% LLMs en cálculos y reglas regulatorias).
2. **Arquitectura Blue-Green sobre Snapshots:**
   - Toda ingesta descarga crudos con `sha256` en `data/raw/` y `manifest.json`, valida invariantes y produce un snapshot atómico SQLite/DuckDB de solo lectura.
   - Cero scraping HTML frágil detrás de login o WAF anti-bot. Si una fuente activa bloqueo WAF, se documenta explícitamente y se resuelve por vía oficial o descarga manual asistida.
3. **Privacidad y Firewall Laboral:**
   - Cero relación con datos bancarios, financieros o pagos locales.
   - Desarrollo y operación estrictamente asíncronos fuera de horario 09:00–18:00 hs L–V.
