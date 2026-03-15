#!/usr/bin/env python3
"""
從 CODiS 氣候觀測資料查詢服務下載指定測站逐時氣溫資料

使用方式：
  1. 修改下方 STATION_ID, STATION_NAME, OUTPUT_CSV, DATE_RANGES
  2. pip install playwright && playwright install chromium
  3. python3 fetch_codis_temp.py

注意事項：
  - 每批查詢日期區間最長 31 天
  - 回傳值 -99.5 表示缺測
  - API 必須在 CODiS 頁面 context 內呼叫（需 session cookie）
"""

import json
import csv
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

# ============ 使用前請修改以下參數 ============
STATION_ID = "C0AJ80"        # 測站站號
STATION_NAME = "板橋"         # 測站名稱（用於顯示）
STN_TYPE = "auto_C0"          # auto_C0=自動站, cwb=人工站
OUTPUT_CSV = "逐時氣溫.csv"    # 輸出 CSV 檔名

# 分批查詢的日期區間（每批最長 31 天）
DATE_RANGES = [
    ("2025-11-24", "2025-11-30"),
    ("2025-12-01", "2025-12-31"),
    ("2026-01-01", "2026-01-31"),
    ("2026-02-01", "2026-02-22"),
]
# ============================================


def fetch_batch(page, start, end):
    """在瀏覽器 context 中呼叫 CODiS API 取得一個區間的逐時資料"""
    print(f"  查詢 {start} ~ {end} ...", end=" ", flush=True)

    result = page.evaluate(f"""
        () => {{
            return new Promise((resolve, reject) => {{
                $.post(
                    '/api/station',
                    {{
                        type: 'date',
                        stn_type: '{STN_TYPE}',
                        stn_ID: '{STATION_ID}',
                        start: '{start}',
                        end: '{end}',
                    }},
                    (json) => resolve(JSON.stringify(json)),
                    'json'
                ).fail((xhr) => reject(xhr.statusText));
            }});
        }}
    """)

    data = json.loads(result)
    return data


def parse_hourly_records(data):
    """從 CODiS API 回應中解析逐時氣溫記錄"""
    records = []

    if "data" not in data:
        print(f"警告：回應中無 data 欄位，keys={list(data.keys())}")
        return records

    station_data = data["data"]

    if isinstance(station_data, list):
        for item in station_data:
            if isinstance(item, dict):
                obs_time = item.get("DataTime", item.get("ObsTime", item.get("DateTime", "")))
                temp = None

                if "WeatherElements" in item:
                    elements = item["WeatherElements"]
                    if "AirTemperature" in elements:
                        air_temp = elements["AirTemperature"]
                        if isinstance(air_temp, dict):
                            temp = air_temp.get("Mean", air_temp.get("Instantaneous", None))
                        else:
                            temp = air_temp
                elif "AirTemperature" in item:
                    air_temp = item["AirTemperature"]
                    if isinstance(air_temp, dict):
                        temp = air_temp.get("Mean", air_temp.get("Instantaneous", None))
                    else:
                        temp = air_temp

                if obs_time and temp is not None:
                    # 過濾缺測值
                    try:
                        temp_float = float(temp)
                        if temp_float == -99.5:
                            records.append((obs_time, ""))  # 缺測以空值記錄
                        else:
                            records.append((obs_time, temp))
                    except (ValueError, TypeError):
                        records.append((obs_time, ""))

    elif isinstance(station_data, dict):
        for key, val in station_data.items():
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict):
                        obs_time = item.get("DataTime", item.get("ObsTime", ""))
                        temp = None
                        if "AirTemperature" in item:
                            air_temp = item["AirTemperature"]
                            if isinstance(air_temp, dict):
                                temp = air_temp.get("Mean", None)
                            else:
                                temp = air_temp
                        if obs_time and temp is not None:
                            try:
                                temp_float = float(temp)
                                if temp_float == -99.5:
                                    records.append((obs_time, ""))
                                else:
                                    records.append((obs_time, temp))
                            except (ValueError, TypeError):
                                records.append((obs_time, ""))

    return records


def main():
    all_records = []

    print(f"開始下載 {STATION_NAME}站({STATION_ID}) 逐時氣溫資料")
    print("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        print("1. 導航到 CODiS 網站...")
        page.goto("https://codis.cwa.gov.tw/StationData",
                  wait_until="networkidle", timeout=30000)
        print("   頁面載入完成")

        page.wait_for_function("typeof $ !== 'undefined'", timeout=10000)
        print("   jQuery 就緒")

        print("\n2. 開始分批查詢資料...")
        for start, end in DATE_RANGES:
            try:
                data = fetch_batch(page, start, end)

                # 第一批輸出 debug 資訊
                if not all_records:
                    if isinstance(data, dict) and "data" in data:
                        sample = data["data"]
                        if isinstance(sample, list) and sample:
                            print(f"\n   [DEBUG] 回應結構: {list(sample[0].keys())[:5]}")

                records = parse_hourly_records(data)
                all_records.extend(records)
                print(f"取得 {len(records)} 筆")

                time.sleep(1)
            except Exception as e:
                print(f"錯誤: {e}")

        browser.close()

    print(f"\n3. 共取得 {len(all_records)} 筆記錄")

    if not all_records:
        print("\n未取得任何資料！可能原因：")
        print("  - 測站停測（嘗試換鄰近測站）")
        print("  - API 結構變更（檢查 debug 輸出）")

    all_records.sort(key=lambda x: x[0])

    print(f"4. 寫入 {OUTPUT_CSV}...")
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["日期時間", "氣溫(℃)"])
        for obs_time, temp in all_records:
            writer.writerow([obs_time, temp])

    # 統計
    valid = [r for r in all_records if r[1] != ""]
    missing = len(all_records) - len(valid)
    if valid:
        temps = [float(r[1]) for r in valid]
        print(f"\n統計摘要：")
        print(f"  有效筆數：{len(valid)} / {len(all_records)} ({len(valid)/len(all_records)*100:.1f}%)")
        print(f"  缺測筆數：{missing}")
        print(f"  最低溫：{min(temps):.1f}°C")
        print(f"  最高溫：{max(temps):.1f}°C")
        print(f"  平均溫：{sum(temps)/len(temps):.1f}°C")

    print(f"\n完成！{OUTPUT_CSV} 已產出。")


if __name__ == "__main__":
    main()
