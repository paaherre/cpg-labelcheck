"""Benchmark runner & comparative report builder for CPG-LabelCheck.

Simple usage:
  python bench/run_benchmark.py --report
  python bench/run_benchmark.py --mode llm --provider openai --model gpt-4o-mini --report
  python bench/run_benchmark.py --mode llm --provider gemini --model gemini-2.5-flash --report
  python bench/run_benchmark.py --export-pack
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cpg_labelcheck.engine import evaluate_case  # noqa: E402

DEFAULT_CASES_PATH = PROJECT_ROOT / "bench" / "cases.jsonl"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "bench" / "results"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "bench" / "report.md"

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "default_model": "gpt-4o-mini",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key_env": "GEMINI_API_KEY",
        "default_model": "gemini-2.5-flash",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "default_model": "openai/gpt-4o-mini",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "default_model": "llama-3.3-70b-versatile",
    },
}


def _load_dotenv_if_present(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env without overriding already-set env vars."""
    target = env_path or (PROJECT_ROOT / ".env")
    if not target.exists():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("_") or "model"


def load_cases(cases_path: Path = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    """Load JSONL benchmark cases preserving file order."""
    cases: list[dict[str, Any]] = []
    with cases_path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                cases.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_no} of {cases_path}: {exc}") from exc
    return cases


def _values_match(expected: Any, actual: Any, *, tolerance: float = 1e-4) -> bool:
    """Compare expected vs predicted value with bool/numeric hygiene."""
    if isinstance(expected, bool):
        return isinstance(actual, bool) and expected is actual
    if isinstance(actual, bool):
        return False
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return abs(float(expected) - float(actual)) <= tolerance
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(
            _values_match(e, a, tolerance=tolerance) for e, a in zip(expected, actual)
        )
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip().lower() == actual.strip().lower()
    return expected == actual


def score_case(case: dict[str, Any], prediction: dict[str, Any] | None) -> dict[str, Any]:
    """Score a single case against non-citation keys in case['expected']."""
    expected = {k: v for k, v in case["expected"].items() if k != "rule"}
    alternatives = case.get("accepted_alternatives") or {}
    tolerances = case.get("float_tolerance") or {}
    if prediction is None:
        return {
            "id": case["id"],
            "domain": case["domain"],
            "passed": False,
            "mismatches": {k: {"expected": v, "actual": None} for k, v in expected.items()},
        }

    mismatches: dict[str, dict[str, Any]] = {}
    for key, exp_val in expected.items():
        act_val = prediction.get(key)
        tol = float(tolerances.get(key, 1e-4))
        candidates = alternatives.get(key, [exp_val])
        if not any(_values_match(cand, act_val, tolerance=tol) for cand in candidates):
            mismatches[key] = {"expected": exp_val, "actual": act_val}

    return {
        "id": case["id"],
        "domain": case["domain"],
        "passed": len(mismatches) == 0,
        "mismatches": mismatches,
    }


def build_llm_prompt(case: dict[str, Any]) -> str:
    """Construct a strict zero-shot JSON prompt specifying exact expected keys."""
    keys = [k for k in case["expected"] if k != "rule"]
    schema_hint = {k: type(case["expected"][k]).__name__ for k in keys}
    return (
        "You are a US FDA 21 CFR regulatory and nutrition labeling expert.\n"
        "Answer the question below using exact current FDA 21 CFR rules "
        "(rounding, %DV increments, RACC, Part 700).\n"
        "Use '<5 mg' for 2 to <5 mg cholesterol and '<1 g' for 0.5 to <1 g carbohydrate/fiber/sugars/protein.\n"
        f"Return ONLY valid JSON with these exact keys and types: {json.dumps(schema_hint)}\n\n"
        f"Question: {case['question']}"
    )


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _load_prediction_rows(predictions_path: Path) -> list[dict[str, Any]]:
    """Load predictions from either JSONL lines or a JSON array file."""
    raw_text = predictions_path.read_text(encoding="utf-8").strip()
    if not raw_text:
        return []
    if raw_text.startswith("["):
        data = json.loads(raw_text)
        if not isinstance(data, list):
            raise ValueError(f"Expected JSON array in {predictions_path}")
        return [row for row in data if isinstance(row, dict)]

    rows: list[dict[str, Any]] = []
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        row = json.loads(line)
        if isinstance(row, dict):
            rows.append(row)
    return rows


def run_engine_benchmark(cases: list[dict[str, Any]], db_path: Path | None = None) -> list[dict[str, Any]]:
    """Run all cases through the 100% deterministic CPG-LabelCheck engine."""
    results: list[dict[str, Any]] = []
    for case in cases:
        t0 = time.perf_counter()
        pred = evaluate_case(case, db_path=db_path)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        scored = score_case(case, pred)
        scored["latency_ms"] = round(elapsed_ms, 3)
        results.append(scored)
    return results


def run_llm_benchmark(
    cases: list[dict[str, Any]],
    *,
    model: str,
    base_url: str,
    api_key: str,
    save_predictions_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Evaluate an OpenAI-compatible LLM endpoint zero-shot on the 50 cases."""
    endpoint = base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    results: list[dict[str, Any]] = []
    saved_rows: list[str] = []

    with httpx.Client(timeout=60.0) as client:
        for case in cases:
            prompt = build_llm_prompt(case)
            payload = {
                "model": model,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            }
            t0 = time.perf_counter()
            resp = client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            content = resp.json()["choices"][0]["message"]["content"]
            pred = _extract_json_object(content)
            scored = score_case(case, pred)
            scored["latency_ms"] = round(elapsed_ms, 1)
            results.append(scored)
            saved_rows.append(
                json.dumps(
                    {"id": case["id"], "model": model, "prediction": pred, "raw_response": content},
                    ensure_ascii=False,
                )
            )

    if save_predictions_path is not None:
        save_predictions_path.parent.mkdir(parents=True, exist_ok=True)
        save_predictions_path.write_text("\n".join(saved_rows) + "\n", encoding="utf-8")

    return results


def run_predictions_benchmark(cases: list[dict[str, Any]], predictions_path: Path) -> list[dict[str, Any]]:
    """Score externally collected JSON or JSONL predictions against ground truth."""
    pred_by_id: dict[str, dict[str, Any] | None] = {}
    for row in _load_prediction_rows(predictions_path):
        cid = row.get("id")
        if not cid:
            continue
        pred = row.get("prediction", row)
        pred_by_id[str(cid)] = pred if isinstance(pred, dict) else None

    return [score_case(case, pred_by_id.get(case["id"])) for case in cases]


def summarize_results(results: list[dict[str, Any]], label: str) -> dict[str, Any]:
    """Compute aggregate and per-domain benchmark metrics."""
    by_domain: dict[str, dict[str, int]] = defaultdict(lambda: {"passed": 0, "total": 0})
    failures: list[dict[str, Any]] = []

    for r in results:
        dom = r["domain"]
        by_domain[dom]["total"] += 1
        if r["passed"]:
            by_domain[dom]["passed"] += 1
        else:
            failures.append(r)

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    latencies = [r["latency_ms"] for r in results if "latency_ms" in r]
    avg_ms = round(sum(latencies) / len(latencies), 3) if latencies else None

    return {
        "runner": label,
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "accuracy_pct": round((passed / total) * 100, 2) if total else 0.0,
        "avg_latency_ms": avg_ms,
        "by_domain": {
            dom: {
                **counts,
                "accuracy_pct": round((counts["passed"] / counts["total"]) * 100, 2),
            }
            for dom, counts in sorted(by_domain.items())
        },
        "failures": failures,
    }


def format_markdown_summary(summary: dict[str, Any]) -> str:
    """Render a single-runner markdown summary."""
    lines = [
        f"## Benchmark Results — `{summary['runner']}`",
        "",
        f"- **Score:** {summary['passed']}/{summary['total']} ({summary['accuracy_pct']}%)",
    ]
    if summary["avg_latency_ms"] is not None:
        lines.append(f"- **Avg latency/case:** {summary['avg_latency_ms']} ms")
    lines.extend(["", "| Domain | Passed | Total | Accuracy |", "| --- | ---: | ---: | ---: |"])
    for dom, stats in summary["by_domain"].items():
        lines.append(f"| `{dom}` | {stats['passed']} | {stats['total']} | {stats['accuracy_pct']}% |")
    if summary["failures"]:
        lines.extend(["", "### Failures", ""])
        for fail in summary["failures"]:
            lines.append(f"- `{fail['id']}` ({fail['domain']}): `{json.dumps(fail['mismatches'])}`")
    return "\n".join(lines) + "\n"


def build_comparative_report(
    cases: list[dict[str, Any]],
    *,
    results_dir: Path = DEFAULT_RESULTS_DIR,
    db_path: Path | None = None,
) -> str:
    """Build full bench/report.md comparing the deterministic engine and all saved model predictions."""
    engine_summary = summarize_results(
        run_engine_benchmark(cases, db_path=db_path),
        "cpg-labelcheck (deterministic)",
    )
    summaries: list[dict[str, Any]] = [engine_summary]

    if results_dir.exists():
        pred_files = sorted(
            [
                p
                for p in results_dir.iterdir()
                if p.is_file() and p.suffix in (".jsonl", ".json") and not p.name.startswith("prompts")
            ]
        )
        for pfile in pred_files:
            rows = _load_prediction_rows(pfile)
            label = str(rows[0]["model"]) if rows and rows[0].get("model") else pfile.stem
            scored = run_predictions_benchmark(cases, pfile)
            summaries.append(summarize_results(scored, label))

    domains = sorted({c["domain"] for c in cases})
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "# CPG-LabelCheck — 50-Case US FDA & USDA Regulatory Benchmark",
        "",
        f"> Generated deterministically on `{generated_utc}` across **{len(cases)} verified cases** "
        "(`21 CFR §101.9`, `21 CFR §101.12`, `21 CFR Part 700`, and `USDA FoodData Central`).",
        "",
        "## Scoreboard",
        "",
        "| System / Model | Score | Accuracy | " + " | ".join(f"`{d}`" for d in domains) + " | Avg Latency |",
        "| --- | ---: | ---: | " + " | ".join("---:" for _ in domains) + " | ---: |",
    ]

    for s in summaries:
        dom_cells = [
            f"{s['by_domain'].get(d, {}).get('passed', 0)}/{s['by_domain'].get(d, {}).get('total', 0)} "
            f"({s['by_domain'].get(d, {}).get('accuracy_pct', 0.0)}%)"
            for d in domains
        ]
        lat = f"{s['avg_latency_ms']} ms" if s["avg_latency_ms"] is not None else "n/a"
        lines.append(
            f"| **{s['runner']}** | {s['passed']}/{s['total']} | **{s['accuracy_pct']}%** | "
            + " | ".join(dom_cells)
            + f" | {lat} |"
        )

    llm_summaries = [s for s in summaries if s is not engine_summary]
    if llm_summaries:
        lines.extend(
            [
                "",
                "## Scoring Methodology",
                "",
                "- **Strict regulatory grading:** formatting differences (e.g. `0.67` vs `0.6667` cups, `'1/2 muffin'` vs `'1/2'`) and dual-valid FDA `%DV` rounding bases under `21 CFR §101.9(d)(7)(ii)` (actual vs. declared grams) are accepted so every reported failure reflects an unambiguous regulatory or arithmetic error.",
                "",
                "## Sample LLM Regulatory Failures",
                "",
            ]
        )
        for s in llm_summaries:
            lines.append(f"### `{s['runner']}` ({s['failed']} failures)")
            lines.append("")
            if not s["failures"]:
                lines.append("- No failures recorded.")
            else:
                for fail in s["failures"]:
                    lines.append(f"- `{fail['id']}` (`{fail['domain']}`): `{json.dumps(fail['mismatches'])}`")
            lines.append("")
    else:
        lines.extend(
            [
                "",
                "## How to Add Frontier LLM Baselines to This Table",
                "",
                "No LLM prediction files were found in `bench/results/` yet. Pick **either** option:",
                "",
                "1. **With an API key** (reads `.env` or environment variables automatically):",
                "   ```powershell",
                "   python bench/run_benchmark.py --mode llm --provider openai --model gpt-4o-mini --report",
                "   python bench/run_benchmark.py --mode llm --provider gemini --model gemini-2.5-flash --report",
                "   ```",
                "2. **Zero API cost (copy-paste in ChatGPT / Claude / Gemini web UI):**",
                "   ```powershell",
                "   python bench/run_benchmark.py --export-pack",
                "   # Paste bench/results/prompts_batch_1.txt and prompts_batch_2.txt in chat,",
                "   # save the merged JSON array into bench/results/<model_name>.json, then run:",
                "   python bench/run_benchmark.py --report",
                "   ```",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def export_prompts(cases: list[dict[str, Any]], dest_path: Path) -> None:
    """Write standardized zero-shot prompts for external LLM evaluation."""
    rows = [{"id": c["id"], "domain": c["domain"], "prompt": build_llm_prompt(c)} for c in cases]
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def export_copy_paste_batches(
    cases: list[dict[str, Any]],
    *,
    out_dir: Path = DEFAULT_RESULTS_DIR,
    batch_size: int = 25,
    max_chars: int = 3800,
) -> list[Path]:
    """Export human/web-chat copy-paste prompt batches sized safely under web input limits."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old_file in out_dir.glob("prompts_batch_*.txt"):
        old_file.unlink()

    header = (
        "You are a US FDA 21 CFR regulatory and nutrition labeling expert.\n"
        "Solve each case using exact current 21 CFR rules (rounding, %DV increments, RACC, Part 700).\n"
        "Use '<5 mg' for 2 to <5 mg cholesterol and '<1 g' for 0.5 to <1 g carbohydrate/fiber/sugars/protein.\n"
        'Return ONLY a single valid JSON array where each element has {"id": "...", "prediction": {...}} '
        "matching the exact expected_keys for that case.\n\n"
    )

    batches: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for c in cases:
        keys = [k for k in c["expected"] if k != "rule"]
        schema = {k: type(c["expected"][k]).__name__ for k in keys}
        item = {"id": c["id"], "expected_keys": schema, "question": c["question"]}
        candidate = current + [item]
        candidate_len = len(header) + len(json.dumps(candidate, indent=2, ensure_ascii=False)) + 1
        if current and (len(candidate) > batch_size or candidate_len > max_chars):
            batches.append(current)
            current = [item]
        else:
            current = candidate
    if current:
        batches.append(current)

    written: list[Path] = []
    for batch_num, items in enumerate(batches, start=1):
        text = header + json.dumps(items, indent=2, ensure_ascii=False) + "\n"
        dest = out_dir / f"prompts_batch_{batch_num}.txt"
        dest.write_text(text, encoding="utf-8")
        written.append(dest)
    return written


def main(argv: list[str] | None = None) -> int:
    _load_dotenv_if_present()

    parser = argparse.ArgumentParser(description="Run CPG-LabelCheck 50-case regulatory benchmark.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH)
    parser.add_argument("--mode", choices=("engine", "llm", "predictions"), default="engine")
    parser.add_argument("--predictions", type=Path, help="JSON/JSONL predictions file for --mode predictions")
    parser.add_argument("--provider", choices=tuple(PROVIDER_PRESETS), default="openai", help="LLM API preset")
    parser.add_argument("--model", help="Model name for --mode llm (defaults to provider preset)")
    parser.add_argument("--base-url", help="Override OpenAI-compatible base URL")
    parser.add_argument("--api-key-env", help="Override env var holding API key for --mode llm")
    parser.add_argument("--save-predictions", type=Path, help="Optional JSONL path to save LLM predictions")
    parser.add_argument("--export-prompts", type=Path, help="Export zero-shot prompts JSONL and exit")
    parser.add_argument(
        "--export-pack",
        action="store_true",
        help="Export copy-paste web-chat prompt batches to bench/results/ and exit",
    )
    parser.add_argument(
        "--report",
        nargs="?",
        const=DEFAULT_REPORT_PATH,
        type=Path,
        help="Build comparative markdown report (defaults to bench/report.md when flag is given)",
    )
    args = parser.parse_args(argv)

    cases = load_cases(args.cases)

    if args.export_prompts is not None:
        export_prompts(cases, args.export_prompts)
        print(f"Exported {len(cases)} prompts to {args.export_prompts}")
        return 0

    if args.export_pack:
        batches = export_copy_paste_batches(cases)
        print("Exported copy-paste batches:")
        for b in batches:
            print(f"  - {b}")
        return 0

    if args.mode == "engine":
        results = run_engine_benchmark(cases)
        label = "cpg-labelcheck-deterministic-engine"
    elif args.mode == "predictions":
        if args.predictions is None:
            parser.error("--predictions is required when --mode predictions")
        results = run_predictions_benchmark(cases, args.predictions)
        label = f"predictions:{args.predictions.name}"
    else:
        preset = PROVIDER_PRESETS[args.provider]
        model = args.model or preset["default_model"]
        base_url = args.base_url or preset["base_url"]
        api_key_env = args.api_key_env or preset["api_key_env"]
        api_key = os.environ.get(api_key_env, "").strip()
        if not api_key:
            parser.error(f"Environment variable {api_key_env} is not set for --mode llm (--provider {args.provider})")

        save_path = args.save_predictions or (DEFAULT_RESULTS_DIR / f"{_safe_filename(model)}.jsonl")
        results = run_llm_benchmark(
            cases,
            model=model,
            base_url=base_url,
            api_key=api_key,
            save_predictions_path=save_path,
        )
        print(f"Saved LLM predictions to {save_path}")
        label = f"llm:{model}"

    summary = summarize_results(results, label)
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(build_comparative_report(cases), encoding="utf-8")
        print(f"Updated comparative report at {args.report}")

    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
