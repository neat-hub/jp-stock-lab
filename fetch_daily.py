
import os
import csv
import json
import urllib.request
import urllib.parse
from datetime import datetime

API_URL = "https://api.jquants.com/v2/equities/bars/daily"
STOCK_CODE = "86970"
OUTPUT_FILE = "86970_daily.csv"

api_key = os.environ.get("JQUANTS_API_KEY")
if not api_key:
    raise RuntimeError("JQUANTS_API_KEY が設定されていません")

all_rows = []
params = {"code": STOCK_CODE}

while True:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{API_URL}?{query}",
        headers={"x-api-key": api_key}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    rows = result.get("data", [])
    all_rows.extend(rows)

    next_key = result.get("pagination_key")
    if not next_key:
        break

    params["pagination_key"] = next_key

if not all_rows:
    raise RuntimeError("日足データが取得できませんでした")

# J-Quants V2の列名を、分析アプリ用の列名に変換
columns = ["Date", "Code", "Open", "High", "Low", "Close", "Volume"]

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()

    for row in sorted(all_rows, key=lambda x: x["Date"]):
        writer.writerow({
            "Date": row.get("Date"),
            "Code": row.get("Code"),
            "Open": row.get("O"),
            "High": row.get("H"),
            "Low": row.get("L"),
            "Close": row.get("C"),
            "Volume": row.get("Vo"),
        })

dates = [row["Date"] for row in all_rows]

print("日足データ取得成功")
print("銘柄コード:", STOCK_CODE)
print("取得件数:", len(all_rows))
print("開始日:", min(dates))
print("最終日:", max(dates))
print("CSV作成:", OUTPUT_FILE)
print("CSV列:", ", ".join(columns))
