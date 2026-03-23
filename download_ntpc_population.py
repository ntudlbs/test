#!/usr/bin/env python3
"""
下載新北市29個行政區人口統計資料（115年2月 / 2026年2月）
資料來源頁面: https://www.ca.ntpc.gov.tw/home.jsp?id=a5688376c95574b4

本程式嘗試從多個政府開放資料平臺自動下載，並為每個行政區產生獨立的CSV檔案。
資料欄位: 區別(district)、里數(village)、鄰數(neighborhood)、
         戶數(home)、男(male)、女(female)、合計(total)
"""

import csv
import json
import os
import sys
import requests

# 新北市29個行政區
DISTRICTS = [
    "板橋區", "三重區", "中和區", "永和區", "新莊區",
    "新店區", "土城區", "蘆洲區", "汐止區", "樹林區",
    "淡水區", "三峽區", "鶯歌區", "瑞芳區", "五股區",
    "泰山區", "林口區", "深坑區", "石碇區", "坪林區",
    "三芝區", "石門區", "八里區", "平溪區", "萬里區",
    "烏來區", "雙溪區", "貢寮區", "金山區",
]

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntpc_population_11502")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/csv, text/html, */*",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}

# 欄位名稱對照（英文 → 中文）
FIELD_MAP_EN_TO_ZH = {
    "district": "區別",
    "village": "里數",
    "neighborhood": "鄰數",
    "home": "戶數",
    "male": "男",
    "female": "女",
    "total": "合計",
}

CSV_FIELDNAMES_ZH = ["區別", "里數", "鄰數", "戶數", "男", "女", "合計"]


def ensure_output_dir():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"輸出目錄: {OUTPUT_DIR}")


def normalize_row(row):
    """將英文欄位名稱轉換為中文"""
    normalized = {}
    for key, value in row.items():
        zh_key = FIELD_MAP_EN_TO_ZH.get(key, key)
        normalized[zh_key] = value
    return normalized


def save_district_csv(district_name, rows, fieldnames=None):
    """將單一行政區的資料存為 CSV"""
    if fieldnames is None:
        fieldnames = CSV_FIELDNAMES_ZH
    filename = f"{district_name}_11502.csv"
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"  已儲存: {filename} ({len(rows)} 筆資料)")
    return filepath


def get_district_name(row):
    """從資料列中取得行政區名稱"""
    for key in ["district", "區別", "行政區", "area", "區"]:
        val = row.get(key, "").strip()
        if val:
            return val
    return ""


def try_quality_data_gov():
    """方法1: 從政府資料開放平臺品質檢測下載（quality.data.gov.tw）"""
    print("\n[方法1] 嘗試從政府資料開放平臺下載...")
    urls = [
        # dataset 26555 - 新北市各區人數統計表
        "https://quality.data.gov.tw/dq_download_csv.php?nid=26555&md5_url=68f42b3f17e19636ad254f6765a93e7e",
        # dataset 125790 - 新北市各區人數統計表（另一版本）
        "https://quality.data.gov.tw/dq_download_csv.php?nid=125790&md5_url=68f42b3f17e19636ad254f6765a93e7e",
        # JSON format
        "https://quality.data.gov.tw/dq_download_json.php?nid=26555&md5_url=68f42b3f17e19636ad254f6765a93e7e",
    ]

    for url in urls:
        try:
            print(f"  嘗試: {url[:80]}...")
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                print(f"  HTTP {resp.status_code}")
                continue

            if url.endswith("csv") or "csv" in url:
                return process_csv_content(resp.text)
            else:
                return process_json_content(resp.text)

        except Exception as e:
            print(f"  失敗: {e}")

    return False


def try_ntpc_opendata():
    """方法2: 從新北市資料開放平臺下載"""
    print("\n[方法2] 嘗試從新北市資料開放平臺下載...")
    dataset_id = "292443D2-FAEF-452C-96CD-33053E7369B6"

    urls = [
        f"https://data.ntpc.gov.tw/api/datasets/{dataset_id}/json?size=1000",
        f"https://data.ntpc.gov.tw/api/datasets/{dataset_id}/csv/file",
        f"https://data.ntpc.gov.tw/api/datasets/{dataset_id}/csv",
    ]

    for url in urls:
        try:
            print(f"  嘗試: {url[:80]}...")
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                print(f"  HTTP {resp.status_code}")
                continue

            content_type = resp.headers.get("content-type", "")
            if "json" in content_type or url.endswith("1000"):
                return process_json_content(resp.text)
            else:
                return process_csv_content(resp.text)

        except Exception as e:
            print(f"  失敗: {e}")

    return False


def try_ris_opendata():
    """方法3: 從內政部戶政司開放資料API下載（里級資料）"""
    print("\n[方法3] 嘗試從內政部戶政司開放資料API下載...")

    # 11502 = 民國115年2月
    urls = [
        "https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP049/11502",  # 區級
        "https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP001/11502",  # 里級
    ]

    for url in urls:
        try:
            print(f"  嘗試: {url[:80]}...")
            resp = requests.get(url, headers=HEADERS, timeout=60)
            if resp.status_code != 200:
                print(f"  HTTP {resp.status_code}")
                continue

            data = resp.json()
            records = data.get("responseData", [])
            if not records:
                print("  API 回傳無資料")
                continue

            print(f"  成功取得 {len(records)} 筆全國資料")

            # Filter for New Taipei City (site_id starts with 65, or county contains 新北)
            ntpc_records = [
                r for r in records
                if r.get("site_id", "").startswith("65")
                or "新北" in r.get("county", "")
            ]

            if not ntpc_records:
                print("  找不到新北市資料")
                continue

            print(f"  篩選出新北市資料 {len(ntpc_records)} 筆")

            # Group by district
            district_data = {}
            for row in ntpc_records:
                dist = row.get("town", row.get("site_id", "")[:8])
                if dist not in district_data:
                    district_data[dist] = []
                district_data[dist].append(row)

            fieldnames = list(ntpc_records[0].keys())
            saved = 0
            for dist_name, rows in district_data.items():
                if dist_name:
                    save_district_csv(dist_name, rows, fieldnames)
                    saved += 1

            if saved > 0:
                print(f"  共儲存 {saved} 個行政區 CSV 檔案")
                return True

        except Exception as e:
            print(f"  失敗: {e}")

    return False


def try_scrape_ca_ntpc():
    """方法4: 從新北市民政局網站抓取"""
    print("\n[方法4] 嘗試從新北市政府民政局網站抓取...")
    import re

    base_url = "https://www.ca.ntpc.gov.tw/home.jsp"

    # Try both known page IDs
    page_ids = ["a5688376c95574b4", "fa9c81c8c2e597b8"]
    for page_id in page_ids:
        try:
            print(f"  嘗試頁面 id={page_id}...")
            resp = requests.get(base_url, params={"id": page_id},
                              headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                continue

            html = resp.text
            # Parse HTML tables
            tables = re.findall(r'<table[^>]*>(.*?)</table>', html,
                              re.DOTALL | re.IGNORECASE)
            for table in tables:
                rows = re.findall(r'<tr[^>]*>(.*?)</tr>', table,
                                re.DOTALL | re.IGNORECASE)
                if len(rows) < 5:
                    continue

                parsed = []
                for row in rows:
                    cells = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row,
                                      re.DOTALL | re.IGNORECASE)
                    cells = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
                    if cells:
                        parsed.append(cells)

                if len(parsed) > 1:
                    header = parsed[0]
                    saved = 0
                    for data_row in parsed[1:]:
                        row_dict = {header[i]: data_row[i]
                                   for i in range(min(len(header), len(data_row)))}
                        dist = get_district_name(row_dict)
                        if any(d in dist for d in DISTRICTS):
                            save_district_csv(dist, [row_dict], header)
                            saved += 1
                    if saved > 0:
                        return True

        except Exception as e:
            print(f"  失敗: {e}")

    return False


def process_csv_content(content):
    """處理CSV內容，依行政區拆分儲存"""
    import io

    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        print("  CSV 無欄位標題")
        return False

    print(f"  CSV 欄位: {reader.fieldnames}")

    all_rows = list(reader)
    if not all_rows:
        print("  CSV 無資料列")
        return False

    print(f"  共 {len(all_rows)} 筆資料")

    # Normalize field names and group by district
    district_data = {}
    for row in all_rows:
        norm_row = normalize_row(row)
        dist = get_district_name(row)
        if not dist:
            dist = get_district_name(norm_row)
        if dist:
            if dist not in district_data:
                district_data[dist] = []
            district_data[dist].append(norm_row)

    if not district_data:
        # Save as single file if can't group by district
        print("  無法按區分組，儲存為單一檔案...")
        filepath = os.path.join(OUTPUT_DIR, "新北市各區人數統計表_11502.csv")
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            f.write(content)
        print(f"  已儲存: {filepath}")
        return True

    saved = 0
    for dist_name, rows in district_data.items():
        save_district_csv(dist_name, rows)
        saved += 1

    print(f"  共儲存 {saved} 個行政區 CSV 檔案")
    return saved > 0


def process_json_content(content):
    """處理JSON內容，依行政區拆分儲存"""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        print(f"  JSON 解析失敗: {e}")
        return False

    if not data or not isinstance(data, list):
        print("  JSON 資料格式不正確")
        return False

    print(f"  JSON 共 {len(data)} 筆資料")
    print(f"  欄位: {list(data[0].keys())}")

    district_data = {}
    for row in data:
        norm_row = normalize_row(row)
        dist = get_district_name(row)
        if not dist:
            dist = get_district_name(norm_row)
        if dist:
            if dist not in district_data:
                district_data[dist] = []
            district_data[dist].append(norm_row)

    if not district_data:
        print("  無法按區分組")
        return False

    saved = 0
    for dist_name, rows in district_data.items():
        save_district_csv(dist_name, rows)
        saved += 1

    print(f"  共儲存 {saved} 個行政區 CSV 檔案")
    return saved > 0


def main():
    print("=" * 60)
    print("新北市29個行政區人口統計資料下載程式")
    print("資料期間: 民國115年2月 (2026年2月)")
    print("來源頁面: https://www.ca.ntpc.gov.tw/home.jsp?id=a5688376c95574b4")
    print("=" * 60)

    ensure_output_dir()

    methods = [
        try_quality_data_gov,
        try_ntpc_opendata,
        try_ris_opendata,
        try_scrape_ca_ntpc,
    ]

    for method in methods:
        if method():
            print("\n" + "=" * 60)
            print("下載完成！")
            print(f"CSV 檔案已儲存至: {OUTPUT_DIR}")
            print("=" * 60)

            files = sorted(os.listdir(OUTPUT_DIR))
            print(f"\n共 {len(files)} 個檔案:")
            for f in files:
                fpath = os.path.join(OUTPUT_DIR, f)
                size = os.path.getsize(fpath)
                print(f"  {f} ({size} bytes)")
            return

    print("\n" + "=" * 60)
    print("所有自動下載方法均失敗。")
    print("\n請手動前往以下網址下載 CSV:")
    print("1. 政府資料開放平臺 — 新北市各區人數統計表:")
    print("   https://data.gov.tw/dataset/26555")
    print("2. 新北市資料開放平臺:")
    print("   https://data.ntpc.gov.tw/datasets/292443D2-FAEF-452C-96CD-33053E7369B6")
    print("3. 新北市民政局各區人口統計:")
    print("   https://www.ca.ntpc.gov.tw/home.jsp?id=a5688376c95574b4")
    print("4. 內政部戶政司:")
    print("   https://www.ris.gov.tw/app/portal/346")
    print("=" * 60)
    sys.exit(1)


if __name__ == "__main__":
    main()
