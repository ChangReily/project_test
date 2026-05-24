"""
twse_fini.py — 下載台灣證交所外資各股持股數量並存成 CSV

用法:
    python twse_fini.py                   # 使用今天日期
    python twse_fini.py --date 20260521   # 指定日期 (YYYYMMDD)
    python twse_fini.py --output result.csv
    python twse_fini.py --retries 5       # 自訂重試次數（預設 3）
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TWSE_URL = "https://www.twse.com.tw/fund/MI_QFIIS"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.twse.com.tw/zh/fund/MI_QFIIS.html",
}

NON_NUMERIC_COLS = {
    "證券代號",
    "證券名稱",
    "國際證券編碼",
    "與前日異動原因(註)",
    "最近一次上市公司申報外資及陸資持股異動日期",
}


def build_session(retries: int) -> requests.Session:
    """建立帶有自動重試機制的 requests Session。

    重試條件：連線逾時、5xx 伺服器錯誤、429 Too Many Requests。
    退避策略：第 n 次重試等待 1.5 × n 秒。

    Args:
        retries: 最大重試次數。

    Returns:
        設定好的 requests.Session。
    """
    retry_strategy = Retry(
        total=retries,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_fini_data(date_str: str, retries: int = 3) -> dict:
    """從 TWSE API 下載外資持股 JSON 資料。

    Args:
        date_str: 日期字串，格式 YYYYMMDD。
        retries: 最大重試次數。

    Returns:
        TWSE API 回傳的 JSON dict。

    Raises:
        SystemExit: 當網路錯誤、JSON 解析失敗或該日無資料時。
    """
    params = {
        "date": date_str,
        "selectType": "ALLBUT0999",
        "response": "json",
    }
    session = build_session(retries)
    try:
        resp = session.get(TWSE_URL, params=params, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        sys.exit(
            f"[錯誤] 連線逾時（已重試 {retries} 次），請確認網路狀況或稍後再試。"
        )
    except requests.exceptions.ConnectionError as exc:
        sys.exit(f"[錯誤] 無法連線至證交所：{exc}\n請確認網路連線是否正常。")
    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "N/A"
        if code == 429:
            sys.exit("[錯誤] 請求過於頻繁（HTTP 429），請稍後再試。")
        elif isinstance(code, int) and code >= 500:
            sys.exit(f"[錯誤] 證交所伺服器錯誤（HTTP {code}），請稍後再試。")
        else:
            sys.exit(f"[錯誤] HTTP 錯誤 {code}：{exc}")
    except requests.RequestException as exc:
        sys.exit(f"[錯誤] 網路請求失敗：{exc}")

    try:
        data = resp.json()
    except ValueError:
        preview = resp.text[:300].strip()
        sys.exit(
            f"[錯誤] 無法解析伺服器回應為 JSON（可能回傳了 HTML 錯誤頁面）。\n"
            f"回應預覽：{preview}"
        )

    if not isinstance(data, dict):
        sys.exit(
            f"[錯誤] 回應格式非預期（應為 JSON 物件，實際為 {type(data).__name__}）。"
        )

    status = data.get("stat", "")
    if status != "OK":
        if "大於可查詢最大日期" in status:
            sys.exit(
                f"[錯誤] 日期 {date_str} 超過可查詢範圍，請輸入過去的交易日。"
            )
        elif "非交易日" in status or "假日" in status:
            sys.exit(f"[錯誤] {date_str} 為非交易日，請改用交易日查詢。")
        else:
            sys.exit(
                f"[錯誤] 證交所回應異常（stat={status!r}）。\n"
                f"可能原因：{date_str} 為非交易日，或日期格式錯誤。"
            )

    return data


def parse_to_dataframe(data: dict) -> pd.DataFrame:
    """將 TWSE JSON 轉為 DataFrame。

    Args:
        data: fetch_fini_data() 回傳的 dict。

    Returns:
        整理後的 DataFrame。

    Raises:
        SystemExit: 欄位定義缺失或資料為空時。
    """
    fields = data.get("fields")
    rows = data.get("data")

    if not fields:
        sys.exit("[錯誤] 回應中缺少欄位定義（fields），資料結構可能已變更。")
    if not rows:
        sys.exit("[錯誤] 資料為空，可能該日無交易資料。")

    # 若有列的欄位數與 fields 不符，提前警告（DataFrame 會以 NaN 補齊）
    expected = len(fields)
    bad_rows = [i for i, row in enumerate(rows) if len(row) != expected]
    if bad_rows:
        print(
            f"[警告] {len(bad_rows)} 列資料欄位數不符（預期 {expected}），"
            f"已以 NaN 補齊。首例：第 {bad_rows[0]} 列。"
        )

    df = pd.DataFrame(rows, columns=fields)

    # 移除千分位逗號，將數值欄位轉型
    numeric_cols = [c for c in df.columns if c not in NON_NUMERIC_COLS]
    for col in numeric_cols:
        df[col] = df[col].apply(
            lambda x: pd.to_numeric(str(x).replace(",", ""), errors="coerce")
            if pd.notna(x)
            else x
        )

    # 回報轉換後仍為 NaN 的欄位
    nan_report = {
        col: int(df[col].isna().sum())
        for col in numeric_cols
        if df[col].isna().any()
    }
    if nan_report:
        print("[警告] 以下欄位含有無法轉換的數值（已標記為 NaN）：")
        for col, count in nan_report.items():
            print(f"         {col}: {count} 筆")

    return df


def save_csv(df: pd.DataFrame, output_path: str) -> None:
    """將 DataFrame 存成 CSV。

    Args:
        df: 要儲存的 DataFrame。
        output_path: 輸出檔案路徑。

    Raises:
        SystemExit: 目錄無法建立或無寫入權限時。
    """
    path = Path(output_path)

    if path.parent != Path(".") and not path.parent.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            print(f"[資訊] 已建立目錄：{path.parent}")
        except OSError as exc:
            sys.exit(f"[錯誤] 無法建立輸出目錄 {path.parent}：{exc}")

    try:
        df.to_csv(path, index=False, encoding="utf-8-sig")
    except PermissionError:
        sys.exit(f"[錯誤] 無寫入權限：{path.resolve()}")
    except OSError as exc:
        sys.exit(f"[錯誤] 儲存 CSV 失敗：{exc}")

    print(f"[完成] 已儲存 {len(df)} 筆資料 → {path.resolve()}")


def parse_args() -> argparse.Namespace:
    today = datetime.today().strftime("%Y%m%d")
    parser = argparse.ArgumentParser(
        description="從台灣證交所下載外資各股持股數量並存成 CSV"
    )
    parser.add_argument(
        "--date",
        default=today,
        metavar="YYYYMMDD",
        help=f"查詢日期，格式 YYYYMMDD（預設：{today}）",
    )
    parser.add_argument(
        "--output",
        default=None,
        metavar="FILE",
        help="輸出 CSV 檔案路徑（預設：twse_fini_<date>.csv）",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        metavar="N",
        help="網路失敗時最大重試次數（預設：3）",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_str = args.date
    output = args.output or f"twse_fini_{date_str}.csv"

    try:
        query_date = datetime.strptime(date_str, "%Y%m%d")
    except ValueError:
        sys.exit(f"[錯誤] 日期格式錯誤：{date_str!r}，請使用 YYYYMMDD 格式。")

    if query_date.date() > datetime.today().date():
        sys.exit(f"[錯誤] 日期 {date_str} 為未來日期，無法查詢尚未發生的資料。")

    print(f"[下載] 查詢日期：{date_str}")
    data = fetch_fini_data(date_str, retries=args.retries)

    title = data.get("title", "")
    if title:
        print(f"[資訊] {title}")

    df = parse_to_dataframe(data)
    save_csv(df, output)


if __name__ == "__main__":
    main()
