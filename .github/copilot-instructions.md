# GitHub Copilot Instructions

## Project Overview

`twse_fini.py` is a Python CLI tool that downloads foreign investor (FINI) shareholding data from the Taiwan Stock Exchange (TWSE) public API and exports it as a CSV file.

## Tech Stack

- **Language**: Python 3.8+
- **Key libraries**: `requests`, `pandas`, `urllib3` (bundled with requests)
- **No framework** — single-file script with argparse CLI

## Code Conventions

- All user-facing messages are in **Traditional Chinese**, prefixed with tags like `[下載]`, `[完成]`, `[錯誤]`, `[警告]`, `[資訊]`
- Docstrings follow **Google style** (Args / Returns / Raises sections)
- Type hints are required on all function signatures
- Exit on unrecoverable errors using `sys.exit("[錯誤] ...")`  — do not raise exceptions to the top level
- Non-numeric columns are tracked in the `NON_NUMERIC_COLS` set; update it if new text columns appear in the API response

## Error Handling Rules

- Network errors must be caught and separated by type: `Timeout`, `ConnectionError`, `HTTPError` (with specific messages for 429 and 5xx), and generic `RequestException`
- Always handle `resp.json()` with a `try/except ValueError` and include a response preview in the error message
- Validate that the API response is a `dict` before accessing keys
- Check `fields` is non-empty before constructing a DataFrame
- Warn (do not exit) on row/column count mismatches and NaN values after numeric conversion
- Auto-create output parent directories; catch `PermissionError` and `OSError` on file write

## API Details

- **Endpoint**: `https://www.twse.com.tw/fund/MI_QFIIS`
- **Params**: `date` (YYYYMMDD), `selectType=ALLBUT0999`, `response=json`
- **Success condition**: `data["stat"] == "OK"`
- **Common failure stats**: future date → `"大於可查詢最大日期"`, holiday → `"非交易日"` or `"假日"`

## Retry Strategy

- Use `urllib3.util.retry.Retry` + `requests.adapters.HTTPAdapter`
- Retry on: `[429, 500, 502, 503, 504]`, `backoff_factor=1.5`
- Default `--retries 3`, configurable via CLI argument

## Workflow

- **Never commit directly to `main`**. All changes must go through a Pull Request.
- Create a feature branch (e.g., `feat/...`, `fix/...`), push it, and open a PR for review before merging.

## CSV Output

- Encoding: `utf-8-sig` (UTF-8 with BOM for Excel compatibility)
- Default filename: `twse_fini_<YYYYMMDD>.csv`
- Numeric columns: strip thousands-separator commas and cast with `pd.to_numeric(..., errors="coerce")`
