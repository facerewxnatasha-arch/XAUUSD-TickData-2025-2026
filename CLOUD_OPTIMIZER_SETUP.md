# XAUUSD cloud optimizer: hourly workflow

This repository now has a fail-closed hourly GitHub Actions workflow. It runs at minute 17 of each hour and can also be started manually from the Actions tab. It does not use a local PC.

## Current behavior

The workflow first tests and runs `research/cloud_gate.py`. Missing prerequisites produce an explicit **blocked / not eligible** report; they do not start an optimizer. A research batch is allowed only when all checks pass and the repository is private. The runner is limited to 600 seconds and must support `--resume` and `--max-runtime-seconds`. The workflow passes the 2025 discovery window and disables OOS evaluation.

The repository is currently public. For that reason, the optimizer step is deliberately held even after data gates pass. Do not place EA source, broker credentials, access tokens, or proprietary optimization results in a public repository.

## Required validation files

### `config/decoder_validation.json`

Use this structure only after an actual MT5-vs-decoded-TKC comparison has passed:

```json
{
  "status": "PASS",
  "comparison": {
    "status": "PASS",
    "mt5_reference_export": "data/reference/mt5_ticks_2025.csv",
    "decoded_tkc_export": "data/decoded/tkc_ticks_2025.csv"
  }
}
```

Both paths must point to non-empty extracted files in this repository. Do not write PASS manually or use a structural TKC inspection as a substitute for comparison with a genuine MT5 reference export.

### `config/ohlc_provenance.json`

Use this structure only after confirming the broker's actual server timezone and validating the bars' source and date coverage:

```json
{
  "status": "PASS",
  "source": "<documented broker data source>",
  "timezone_confirmed": true,
  "broker_timezone": "<confirmed broker timezone and DST convention>",
  "bars_file": "data/ohlc/XAUUSD_2025.csv",
  "coverage_start": "2025-01-01",
  "coverage_end": "2026-01-01"
}
```

The referenced bars file must be non-empty and cover the full 2025 calendar year. `coverage_end` is exclusive. Never label the timestamps UTC unless the source confirms that they are UTC.

## Runner contract

`research/autonomous_loop.py` must implement:

- `--resume` to resume the same durable checkpoint rather than restarting or repeating completed candidates;
- `--max-runtime-seconds 600` to finish a bounded batch;
- checkpoint writes to the directory in `RAGTV_CHECKPOINT_DIR`;
- reports to `RAGTV_OUTPUT_DIR`;
- strict use of the discovery window in `RAGTV_DISCOVERY_START` and `RAGTV_DISCOVERY_END_EXCLUSIVE`;
- no OOS file reads when `RAGTV_OUT_OF_SAMPLE_ENABLED=false`;
- atomic checkpoint updates so an interrupted job cannot corrupt its last good state.

The workflow restores the latest available GitHub Actions cache and uploads a 30-day artifact snapshot on private repositories. GitHub cache is best-effort, not permanent storage. Add Dropbox or Box backup only after choosing a secure private repository and configuring a narrowly scoped token as a GitHub Actions secret; never commit credentials.

## Safety rules

- A missing or malformed prerequisite blocks optimization.
- 2025 is discovery/WFO only. 2026 is reserved and must not be used by the recurring worker.
- No live trading or broker login is performed by this workflow.
- A candidate reaching the WFO threshold must stop for freeze review; do not automatically tune on OOS feedback.
- `out_of_sample_worst_case_equity_recovery_factor >= 100` is a target, never a guaranteed result.
