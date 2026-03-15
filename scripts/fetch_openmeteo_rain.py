#!/usr/bin/env python3
"""
從 Open-Meteo Historical Weather API 下載指定地點逐時降雨資料

使用方式：
  1. 修改下方 LATITUDE, LONGITUDE, LOCATION_NAME, START_DATE, END_DATE, OUTPUT_CSV
  2. python3 fetch_openmeteo_rain.py（無需額外依賴，僅用 curl）

注意事項：
  - 免費、不需 API key（非商業用途）
  - 不需分批，API 可一次查詢數月
  - 資料基於 ERA5 再分析模型，解析度約 10km
  - 透過 curl 呼叫（避免 macOS Python SSL 憑證問題）
  - API 文件：https://open-meteo.com/en/docs/historical-weather-api
"""

import json
import csv
import subprocess
import urllib.parse

# ============ 使用前請修改以下參數 ============
LATITUDE = 25.0118          # 目標緯度
LONGITUDE = 121.5131        # 目標經度
LOCATION_NAME = "永和"       # 地點名稱（用於顯示）
START_DATE = "2025-11-24"   # 起始日期 YYYY-MM-DD
END_DATE = "2026-02-24"     # 結束日期 YYYY-MM-DD
OUTPUT_CSV = "逐時降雨.csv"  # 輸出 CSV 檔名
TIMEZONE = "Asia/Taipei"

# 要擷取的欄位（可依需求增減）
HOURLY_VARS = [
    "precipitation",      # 總降水量 (mm)，含雨+雪
    "rain",               # 純雨量 (mm)，不含雪
    "temperature_2m",     # 氣溫 (°C)，附帶參考
]
# ============================================


def fetch_data():
    """呼叫 Open-Meteo Archive API"""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "hourly": ",".join(HOURLY_VARS),
        "timezone": TIMEZONE,
    }

    url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)
    print(f"呼叫 API: {url[:120]}...")

    result = subprocess.run(
        ["curl", "-s", url],
        capture_output=True, text=True, timeout=60
    )
    if result.returncode != 0:
        raise RuntimeError(f"curl 失敗: {result.stderr}")

    data = json.loads(result.stdout)
    if "error" in data:
        raise RuntimeError(f"API 錯誤: {data['error']}")

    return data


def main():
    print(f"開始下載 {LOCATION_NAME} ({LATITUDE}, {LONGITUDE}) 逐時降雨資料")
    print(f"日期區間：{START_DATE} ~ {END_DATE}")
    print("=" * 60)

    data = fetch_data()

    # 解析 metadata
    print(f"\n解析度座標：{data['latitude']}, {data['longitude']}")
    print(f"海拔：{data.get('elevation', '?')} m")
    print(f"時區：{data['timezone']} ({data['timezone_abbreviation']})")

    hourly = data["hourly"]
    times = hourly["time"]
    precip = hourly["precipitation"]
    rain = hourly["rain"]
    temp = hourly["temperature_2m"]

    total = len(times)
    print(f"\n總筆數：{total}")

    # 寫入 CSV
    print(f"寫入 {OUTPUT_CSV}...")
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["日期時間", "降水量(mm)", "雨量(mm)", "氣溫(℃)"])
        for i in range(total):
            writer.writerow([
                times[i],
                precip[i] if precip[i] is not None else "",
                rain[i] if rain[i] is not None else "",
                temp[i] if temp[i] is not None else "",
            ])

    # 統計
    valid_precip = [p for p in precip if p is not None]
    valid_rain = [r for r in rain if r is not None]
    valid_temp = [t for t in temp if t is not None]
    missing = total - len(valid_precip)

    rainy_hours = [p for p in valid_precip if p > 0]
    total_precip = sum(valid_precip)
    total_rain = sum(valid_rain)

    # 按日統計
    daily_rain = {}
    for i in range(total):
        day = times[i][:10]
        if precip[i] is not None:
            daily_rain[day] = daily_rain.get(day, 0) + precip[i]

    rainy_days = sum(1 for v in daily_rain.values() if v > 0.1)  # >0.1mm 算有雨
    max_day = max(daily_rain.items(), key=lambda x: x[1]) if daily_rain else ("N/A", 0)

    print(f"\n{'='*60}")
    print(f"統計摘要（{START_DATE} ~ {END_DATE}）")
    print(f"{'='*60}")
    print(f"  有效筆數：{len(valid_precip)} / {total} ({len(valid_precip)/total*100:.1f}%)")
    print(f"  缺測筆數：{missing}")
    print(f"  ---")
    print(f"  累積總降水量：{total_precip:.1f} mm")
    print(f"  累積純雨量：  {total_rain:.1f} mm")
    print(f"  有降水時數：  {len(rainy_hours)} 小時 ({len(rainy_hours)/len(valid_precip)*100:.1f}%)")
    print(f"  有雨天數：    {rainy_days} 天 / {len(daily_rain)} 天")
    print(f"  單日最大降水：{max_day[0]} ({max_day[1]:.1f} mm)")
    print(f"  ---")
    if valid_temp:
        print(f"  氣溫範圍：{min(valid_temp):.1f}°C ~ {max(valid_temp):.1f}°C（均溫 {sum(valid_temp)/len(valid_temp):.1f}°C）")

    print(f"\n完成！{OUTPUT_CSV} 已產出。")


if __name__ == "__main__":
    main()
