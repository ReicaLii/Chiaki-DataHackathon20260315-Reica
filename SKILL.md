---
name: taiwan-research-data
description: 搜集台灣營運研究用外部資料（氣溫、降雨、假期）。當需要取得台灣逐時氣溫、逐時降雨量、國定假日、連假、補班等資料時使用此 skill。
---

# 台灣研究資料搜集

搜集台灣氣象與假期資料，用於餐廳營運分析、排班規劃等研究專題。提供三條標準工作流程：氣溫（CODiS）、降雨（Open-Meteo）、假期（人事行政總處）。

---

## 任務一：台灣逐時氣溫（CODiS）

### 資料來源

- **中央氣象署 CODiS**：https://codis.cwa.gov.tw/StationData
- **API endpoint**：`POST https://codis.cwa.gov.tw/api/station`

> **⚠ 已知問題**：CODiS 的 WAF 可能阻擋 API 請求（headless 與真實瀏覽器皆會被拒絕，回傳 "Request Rejected"）。若遇此問題，氣溫資料可改用 Open-Meteo（參考任務二的 `temperature_2m` 欄位），但精度略低於氣象站實測。

### 測站選擇

依研究地點選擇最近的自動氣象站。常用測站：

| 站名 | 站號 | 類型 | 位置 |
|------|------|------|------|
| 板橋 | C0AJ80 | auto_C0 | 新北市板橋區 |
| 永和 | C0AH10 | auto_C0 | 新北市永和區 |
| 台北 | 466920 | cwb | 台北市 |

> **注意**：部分測站可能停測，API 回傳 `-99.5` 表示無效資料。遇此狀況改用鄰近測站替代。

### 工作流程

1. **確認參數**：向用戶確認目標地點、日期區間
2. **複製腳本**：將 `scripts/fetch_codis_temp.py` 複製到目標輸出目錄
3. **修改腳本參數**：
   - `STATION_ID`：測站站號
   - `STATION_NAME`：測站名稱
   - `OUTPUT_CSV`：輸出檔名
   - `DATE_RANGES`：日期區間（每批最長 31 天，避免 API 限制）
4. **安裝依賴**：`pip install playwright && playwright install chromium`
5. **執行腳本**：`python3 fetch_codis_temp.py`
6. **驗證資料**：檢查 CSV 筆數（天數 × 24）、缺測比例、溫度合理範圍
7. **撰寫 metadata**：參考 `references/output-templates.md` 中的氣溫 metadata 模板

### CODiS API 參數

```
POST /api/station
Content-Type: application/x-www-form-urlencoded

type=date
stn_type=auto_C0    # 自動站用 auto_C0，人工站用 cwb
stn_ID=C0AJ80       # 測站站號
start=2025-11-24    # YYYY-MM-DD
end=2025-11-30      # 每批最長 31 天
```

API 必須在 CODiS 頁面 context 內透過 jQuery `$.post()` 呼叫（需要 session cookie），因此使用 Playwright 瀏覽器自動化。

### 資料品質檢查

- 預期筆數 = 天數 × 24
- `-99.5` 或空值 = 缺測
- 台灣合理氣溫範圍：-5°C ~ 42°C

---

## 任務二：台灣逐時降雨（Open-Meteo）

### 資料來源

- **Open-Meteo Historical Weather API**：https://open-meteo.com/en/docs/historical-weather-api
- **API endpoint**：`GET https://archive-api.open-meteo.com/v1/archive`
- **授權**：免費、不需 API key（非商業用途）
- **資料模型**：ERA5 再分析 + 地面觀測站校正，空間解析度約 10 km

### 工作流程

1. **確認參數**：向用戶確認目標地點（需轉為經緯度）、日期區間
2. **複製腳本**：將 `scripts/fetch_openmeteo_rain.py` 複製到目標輸出目錄
3. **修改腳本參數**：
   - `LATITUDE` / `LONGITUDE`：目標座標
   - `LOCATION_NAME`：地點名稱
   - `START_DATE` / `END_DATE`：日期區間
   - `OUTPUT_CSV`：輸出檔名
   - `HOURLY_VARS`：需要的氣象變數（可擴充）
4. **執行腳本**：`python3 fetch_openmeteo_rain.py`（無需額外依賴，僅用 curl）
5. **驗證資料**：檢查筆數（天數 × 24）、缺測比例
6. **撰寫 metadata**：參考 `references/output-templates.md` 中的降雨 metadata 模板

### Open-Meteo API 參數

```
GET /v1/archive?latitude=25.0118&longitude=121.5131
    &start_date=2025-11-24
    &end_date=2026-02-24
    &hourly=precipitation,rain,temperature_2m
    &timezone=Asia/Taipei
```

- 不需分批，API 可一次查詢數月
- 透過 `curl` 呼叫（避免 Python SSL 憑證問題）
- 回傳 JSON，含 `hourly.time[]` + 各變數陣列

### 常用座標

| 地點 | 緯度 | 經度 |
|------|------|------|
| 永和區 | 25.0118 | 121.5131 |
| 板橋區 | 25.0146 | 121.4593 |
| 台北車站 | 25.0478 | 121.5170 |

### 可用氣象變數

| 變數名稱 | 說明 | 單位 |
|---------|------|------|
| `precipitation` | 總降水量（雨+雪） | mm |
| `rain` | 純雨量（不含雪） | mm |
| `temperature_2m` | 地面 2m 氣溫 | °C |
| `relative_humidity_2m` | 相對濕度 | % |
| `wind_speed_10m` | 10m 風速 | km/h |
| `weather_code` | WMO 天氣代碼 | — |

> **降水量 vs 雨量**：台灣低海拔冬季幾乎無降雪，兩欄數值通常相同。

### 資料品質檢查

- 預期筆數 = 天數 × 24
- Open-Meteo 基於模型再分析，通常無缺測（100% 覆蓋）
- 精度略低於氣象站實測，適合趨勢分析

---

## 任務三：台灣勞工假期

### 資料來源

- **行政院人事行政總處**：https://www.dgpa.gov.tw（搜尋「辦公日曆表」）
- **WebSearch 關鍵字**：`台灣 {年份} 國定假日 行事曆 連假 補班 勞工`

### 適用法規

- 《勞動基準法》國定假日（勞工適用）
- 2025/5/28 起新增 5 項國定假日：小年夜、勞動節、孔子誕辰紀念日、光復節、行憲紀念日
- 2025 年下半年起實施「補假不補班」新制

### 假日類型定義

| 類型 | 說明 |
|------|------|
| 例假日 | 每週六（勞基法規定不可調移） |
| 休息日 | 每週日 |
| 國定假日 | 法定假日，逢例假日/休息日需補假 |
| 補假 | 國定假日逢週末時，擇最近工作日補放 |
| 連假 | 國定假日 + 週末自然串連達 3 天以上 |
| 補班 | 為製造連假而調移的上班日（2025 下半年起取消） |

### 工作流程

1. **確認參數**：向用戶確認目標年份/月份範圍
2. **搜尋官方資料**：
   - WebSearch 搜尋「台灣 {年份} 國定假日 行事曆 連假 補班 勞工」
   - 優先參考人事行政總處、勞動部公告
3. **計算星期**：驗算每個假日的星期幾是否正確（從已知日期推算）
4. **建立 Markdown**：參考 `references/output-templates.md` 中的假期模板，包含：
   - 連假總覽表（名稱、日期、天數、說明）
   - 逐月表格（日期 | 星期 | 類型 | 備註）
   - 每月休假天數統計
   - 全期間統計（總天數、休假天數、工作天數）
5. **交叉驗證**：至少對照 2 個來源確認日期正確

### 國定假日速查（勞工適用）

| 假日 | 日期 | 備註 |
|------|------|------|
| 元旦 | 1/1 | |
| 小年夜 | 除夕前一天 | 2025 新增 |
| 除夕 | 農曆 12/30 | 每年不同 |
| 春節 | 農曆 1/1-1/3 | |
| 和平紀念日 | 2/28 | |
| 兒童節 | 4/4 | |
| 清明節 | 4/4 或 4/5 | 依節氣 |
| 勞動節 | 5/1 | 2025 新增（勞工本即適用，現全民適用） |
| 端午節 | 農曆 5/5 | 每年不同 |
| 孔子誕辰 | 9/28 | 2025 新增 |
| 中秋節 | 農曆 8/15 | 每年不同 |
| 國慶日 | 10/10 | |
| 光復節 | 10/25 | 2025 新增 |
| 行憲紀念日 | 12/25 | 2025 新增 |

---

## 輸出規範

所有搜集的資料放在研究專題對應子目錄，結構如下：

```
研究專題/{project}/
├── 氣象資料/
│   ├── {站名}逐時氣溫.csv         — UTF-8 with BOM，欄位：日期時間, 氣溫(℃)
│   ├── {站名}逐時氣溫.md          — metadata 說明文件
│   ├── {地點}逐時降雨.csv         — UTF-8 with BOM，欄位：日期時間, 降水量(mm), 雨量(mm), 氣溫(℃)
│   ├── {地點}逐時降雨.md          — metadata 說明文件
│   ├── fetch_codis_temp.py        — CODiS 氣溫擷取腳本
│   └── fetch_rain.py              — Open-Meteo 降雨擷取腳本
├── 台灣假期.md                     — 假期資料表
└── ...其他研究資料
```
