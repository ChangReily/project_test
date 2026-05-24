"""
twse_fini.py — 下載台灣證交所外資各股持股數量並存成 CSV

用法:
    python twse_fini.py                   # 使用今天日期
    python twse_fini.py --date 20260523   # 指定日期 (YYYYMMDD)
    python twse_fini.py --output result.csv
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

TWSE_URL = "https://www.twse.com.tw/fund/MI_QFIIS"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.twse.com.tw/zh/fund/MI_QFIIS.html",
}


def fetch_fini_data(date_str: str) -> dict:
    """從 TWSE API 下載外資持股 JSON 資料。

    Args:
        date_str: 日期字串，格式 YYYYMMDD。

    Returns:
        TWSE API 回傳的 JSON dict。

    Raises:
        SystemExit: 當 HTTP 錯誤或該日無資料時。
    """
    params = {
        "date": date_str,
        "selectType": "ALLBUT0999",
        "response": "json",
    }
    try:
        resp = requests.get(TWSE_URL, params=params, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as exc:
        sys.exit(f"[錯誤] HTTP 請求失敗：{exc}")

    data = resp.json()

    status = data.get("stat", "")
    if status != "OK":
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
    """
    fields = data.get("fields", [])
    rows = data.get("data", [])

    if not rows:
        sys.exit("[錯誤] 資料為空，可能該日無交易資料。")

    df = pd.DataFrame(rows, columns=fields)

    # 移除千分位逗號，將數值欄位轉型（有些欄位 API 已回傳 float）
    numeric_cols = [c for c in df.columns if c not in ("證券代號", "證券名稱", "國際證券編碼", "與前日異動原因(註)", "最近一次上市公司申報外資及陸資持股異動日期")]
    for col in numeric_cols:
        df[col] = df[col].apply(
            lambda x: pd.to_numeric(str(x).replace(",", ""), errors="coerce") if pd.notna(x) else x
        )

    return df


def save_csv(df: pd.DataFrame, output_path: str) -> None:
    """將 DataFrame 存成 CSV。

    Args:
        df: 要儲存的 DataFrame。
        output_path: 輸出檔案路徑。
    """
    path = Path(output_path)
    df.to_csv(path, index=False, encoding="utf-8-sig")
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
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_str = args.date
    output = args.output or f"twse_fini_{date_str}.csv"

    # 基本格式驗證
    try:
        datetime.strptime(date_str, "%Y%m%d")
    except ValueError:
        sys.exit(f"[錯誤] 日期格式錯誤：{date_str!r}，請使用 YYYYMMDD 格式。")

    print(f"[下載] 查詢日期：{date_str}")
    data = fetch_fini_data(date_str)

    title = data.get("title", "")
    if title:
        print(f"[資訊] {title}")

    df = parse_to_dataframe(data)
    save_csv(df, output)


if __name__ == "__main__":
    main()
