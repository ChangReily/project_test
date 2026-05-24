# twse_fini — 台灣證交所外資持股下載工具

從台灣證券交易所（TWSE）公開 API 下載外資及陸資各股持股數量，並匯出為 CSV 檔案。

## 環境需求

- Python 3.8+
- 套件：`requests >= 2.31.0`、`pandas >= 2.0.0`

```bash
pip install -r requirements.txt
```

## 用法

```bash
# 使用今天日期
python twse_fini.py

# 指定查詢日期（YYYYMMDD）
python twse_fini.py --date 20260521

# 指定輸出路徑
python twse_fini.py --date 20260521 --output data/result.csv

# 自訂重試次數（預設 3）
python twse_fini.py --date 20260521 --retries 5
```

## 輸出欄位

| 欄位 | 說明 |
|---|---|
| 證券代號 | 股票代碼 |
| 證券名稱 | 公司名稱 |
| 國際證券編碼 | ISIN |
| 發行股數 | 總發行量 |
| 外資及陸資尚可投資股數 | 剩餘可買入股數 |
| 全體外資及陸資持有股數 | 外資實際持有數 |
| 外資及陸資尚可投資比率 | 剩餘可投資比率（%） |
| 全體外資及陸資持股比率 | 外資持股比率（%） |
| 外資及陸資共用法令投資上限比率 | 法定上限（%） |

輸出檔名預設為 `twse_fini_<YYYYMMDD>.csv`，編碼為 `UTF-8 BOM`（可直接用 Excel 開啟）。

## 錯誤處理

| 情境 | 行為 |
|---|---|
| 網路逾時 / 5xx / 429 | 自動重試（指數退避），超過上限後顯示錯誤訊息 |
| DNS 解析失敗 / 無網路 | 顯示連線錯誤並結束 |
| 伺服器回傳非 JSON | 印出回應預覽供除錯 |
| 未來日期 | 在呼叫 API 前即阻擋 |
| 非交易日 / 假日 | 顯示明確提示 |
| 欄位數不符 | 印出警告，以 NaN 補齊繼續執行 |
| 數值無法轉換 | 逐欄印出 NaN 數量警告 |
| 輸出目錄不存在 | 自動建立 |
| 無寫入權限 | 顯示錯誤並結束 |

## 資料來源

[台灣證交所 MI_QFIIS](https://www.twse.com.tw/zh/fund/MI_QFIIS.html)
