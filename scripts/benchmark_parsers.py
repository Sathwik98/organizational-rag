#!/usr/bin/env python3
"""Benchmark LiteParse vs pdfplumber on your knowledge base files.

Usage:
    uv run python scripts/benchmark_parsers.py [--output-dir ./benchmark_results]
"""

from __future__ import annotations

import argparse
import io
import json
import time
from pathlib import Path

import pdfplumber
import tiktoken

# ---------------------------------------------------------------------------
# Parser implementations (independent of your service layer for fairness)
# ---------------------------------------------------------------------------


def parse_with_liteparse(file_path: Path) -> str:
    """Parse using liteparse."""
    from liteparse import parse_file
    result = parse_file(str(file_path))
    # liteparse typically returns a Document with .text or markdown
    return str(result)


def parse_with_pdfplumber_pdf(file_path: Path) -> str:
    """Parse PDF using pdfplumber."""
    pages: list[str] = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
    return "\n\n".join(pages)


def parse_with_pdfplumber_docx(file_path: Path) -> str:
    """Parse DOCX using python-docx."""
    from docx import Document
    doc = Document(str(file_path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


# ---------------------------------------------------------------------------
# Benchmark runner
# ---------------------------------------------------------------------------

tokenizer = tiktoken.get_encoding("cl100k_base")


def benchmark_file(file_path: Path, *, use_liteparse: bool) -> dict:
    """Parse a single file and return metrics."""
    start = time.perf_counter()
    error = None
    text = ""

    try:
        if use_liteparse:
            text = parse_with_liteparse(file_path)
        elif file_path.suffix.lower() == ".pdf":
            text = parse_with_pdfplumber_pdf(file_path)
        else:
            text = parse_with_pdfplumber_docx(file_path)
    except Exception as exc:
        error = str(exc)

    elapsed = time.perf_counter() - start
    tokens = tokenizer.encode(text) if text else []

    return {
        "file": str(file_path),
        "parser": "liteparse" if use_liteparse else "pdfplumber",
        "time_seconds": round(elapsed, 3),
        "chars": len(text),
        "tokens": len(tokens),
        "error": error,
    }


def run_benchmarks(raw_dir: Path, output_dir: Path) -> dict:
    """Run both parsers on all files in raw_dir, compare results."""
    files = sorted(raw_dir.glob("*"))
    if not files:
        print(f"No files found in {raw_dir}")
        return {}

    results: list[dict] = []

    for file_path in files:
        if file_path.suffix.lower() not in (".pdf", ".docx"):
            continue

        print(f"\n--- {file_path.name} ---")

        # LiteParse
        print("  Running liteparse...", end=" ", flush=True)
        r1 = benchmark_file(file_path, use_liteparse=True)
        results.append(r1)
        status = "OK" if not r1["error"] else f"ERROR: {r1['error']}"
        print(f"{status} ({r1['time_seconds']}s, {r1['tokens']} tokens)")

        # pdfplumber
        print("  Running pdfplumber...", end=" ", flush=True)
        r2 = benchmark_file(file_path, use_liteparse=False)
        results.append(r2)
        status = "OK" if not r2["error"] else f"ERROR: {r2['error']}"
        print(f"{status} ({r2['time_seconds']}s, {r2['tokens']} tokens)")

        # Compare
        if not r1["error"] and not r2["error"]:
            delta = r1["tokens"] - r2["tokens"]
            sign = "+" if delta > 0 else ""
            print(f"  → liteparse has {sign}{delta} more tokens than pdfplumber")

    # Save results
    output_dir.mkdir(exist_ok=True)
    report_path = output_dir / "benchmark_report.json"
    report_path.write_text(json.dumps(results, indent=2))
    print(f"\nFull report saved to {report_path}")

    return results


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def print_summary(results: list[dict]) -> None:
    """Print a comparison table."""
    if not results:
        return

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"{'File':<30} {'Parser':<12} {'Time(s)':<10} {'Tokens':<10} {'Status'}")
    print("-" * 70)

    for r in results:
        status = "✓" if not r["error"] else "✗ ERROR"
        fname = Path(r["file"]).name[:28]
        print(f"{fname:<30} {r['parser']:<12} {r['time_seconds']:<10} {r['tokens']:<10} {status}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark LiteParse vs pdfplumber")
    parser.add_argument(
        "--raw-dir",
        default="./knowledge_base/raw",
        help="Directory containing PDF/DOCX files",
    )
    parser.add_argument(
        "--output-dir",
        default="./benchmark_results",
        help="Directory to save benchmark report",
    )
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    output_dir = Path(args.output_dir)

    print(f"Benchmarking files in {raw_dir.resolve()}")
    print("=" * 70)

    results = run_benchmarks(raw_dir, output_dir)
    print_summary(results)


if __name__ == "__main__":
    main()
