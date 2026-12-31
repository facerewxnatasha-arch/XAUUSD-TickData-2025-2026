#!/usr/bin/env python3
"""Fail-closed prerequisite gate for the hourly XAUUSD research workflow.

This script never starts an optimizer. It only reports whether the required
validated inputs and resumable runner are present and well-formed.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PASS_VALUES = {"PASS", "PASSED", "SUCCESS"}
INVALID_TIMEZONES = {"", "UNKNOWN", "TBD", "NOT_SET", "UNCONFIRMED"}


def _status_passes(value: Any) -> bool:
    return isinstance(value, str) and value.strip().upper() in PASS_VALUES


def _read_json(path: Path, label: str, blockers: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        blockers.append(f"Missing {label}: {path.relative_to(ROOT)}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        blockers.append(f"Cannot read {label} ({path.relative_to(ROOT)}): {exc}")
        return None
    if not isinstance(data, dict):
        blockers.append(f"{label} must contain a JSON object")
        return None
    return data


def _repo_file(raw_path: Any, label: str, blockers: list[str]) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        blockers.append(f"{label} path is missing")
        return None
    candidate = (ROOT / raw_path).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        blockers.append(f"{label} must be a repository-relative path")
        return None
    if not candidate.is_file() or candidate.stat().st_size == 0:
        blockers.append(f"{label} file is missing or empty: {raw_path}")
        return None
    if candidate.suffix.lower() in {".zip", ".7z", ".rar"}:
        blockers.append(f"{label} must be an extracted data file, not an archive: {raw_path}")
        return None
    return candidate


def evaluate(root: Path = ROOT) -> list[str]:
    """Return blockers. An empty list means the workflow prerequisites pass."""
    global ROOT
    ROOT = root.resolve()
    blockers: list[str] = []

    decoder = _read_json(ROOT / "config" / "decoder_validation.json", "decoder validation report", blockers)
    if decoder is not None:
        if not _status_passes(decoder.get("status")):
            blockers.append("config/decoder_validation.json must have top-level status=PASS")
        comparison = decoder.get("comparison")
        if not isinstance(comparison, dict):
            blockers.append("decoder validation must include a comparison object")
        else:
            if not _status_passes(comparison.get("status")):
                blockers.append("decoder comparison status must be PASS")
            _repo_file(comparison.get("mt5_reference_export"), "MT5 reference export", blockers)
            _repo_file(comparison.get("decoded_tkc_export"), "decoded TKC export", blockers)

    provenance = _read_json(ROOT / "config" / "ohlc_provenance.json", "2025 OHLC provenance manifest", blockers)
    if provenance is not None:
        if not _status_passes(provenance.get("status")):
            blockers.append("2025 OHLC provenance manifest must have status=PASS")
        if provenance.get("timezone_confirmed") is not True:
            blockers.append("2025 OHLC manifest must set timezone_confirmed=true")
        timezone = provenance.get("broker_timezone")
        if not isinstance(timezone, str) or timezone.strip().upper() in INVALID_TIMEZONES:
            blockers.append("2025 OHLC manifest must identify the confirmed broker_timezone")
        if not isinstance(provenance.get("source"), str) or not provenance.get("source", "").strip():
            blockers.append("2025 OHLC manifest must identify its data source")
        _repo_file(provenance.get("bars_file"), "2025 OHLC bars", blockers)
        try:
            start = date.fromisoformat(str(provenance.get("coverage_start", ""))[:10])
            end = date.fromisoformat(str(provenance.get("coverage_end", ""))[:10])
            if start > date(2025, 1, 1) or end < date(2026, 1, 1):
                blockers.append("OHLC coverage must span the full 2025 calendar year [2025-01-01, 2026-01-01)")
        except ValueError:
            blockers.append("OHLC manifest coverage_start/coverage_end must be ISO dates")

    runner = ROOT / "research" / "autonomous_loop.py"
    if not runner.is_file():
        blockers.append("Missing resumable optimizer runner: research/autonomous_loop.py")
    else:
        try:
            runner_text = runner.read_text(encoding="utf-8")
            if "--resume" not in runner_text or "--max-runtime-seconds" not in runner_text:
                blockers.append("Optimizer runner must support --resume and --max-runtime-seconds before hourly execution")
        except (OSError, UnicodeError) as exc:
            blockers.append(f"Cannot inspect optimizer runner: {exc}")

    return blockers


def main() -> int:
    blockers = evaluate()
    eligible = not blockers
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as handle:
            handle.write(f"eligible={'true' if eligible else 'false'}\n")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = ["## XAUUSD hourly research gate", "", f"**Eligible:** {'YES' if eligible else 'NO'}", ""]
    if blockers:
        lines.append("### Blocking prerequisites")
        lines.extend(f"- {item}" for item in blockers)
    else:
        lines.append("All declared input and runner prerequisites passed. The optimizer step is still separately restricted to private repositories.")
    print("\n".join(lines))
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    # Missing prerequisites are an expected blocked state, not a workflow error.
    return 0


if __name__ == "__main__":
    sys.exit(main())
