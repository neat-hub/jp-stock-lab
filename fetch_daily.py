
import os
import csv
import json
import math
import urllib.request
import urllib.parse

API_URL = "https://api.jquants.com/v2/equities/bars/daily"
STOCK_CODE = "86970"
OUTPUT_FILE = "86970_daily.csv"


def to_number(value):
    if value is None or value == "":
        return None
    return float(value)


def moving_average(values, period):
    result = [None] * len(values)

    for i in range(period - 1, len(values)):
        window = values[i - period + 1:i + 1]
        result[i] = sum(window) / period

    return result


def true_range(high, low, previous_close):
    if previous_close is None:
        return high - low

    return max(
        high - low,
        abs(high - previous_close),
        abs(low - previous_close)
    )


def atr_wilder(highs, lows, closes, period):
    tr_values = []

    for i in range(len(closes)):
        previous_close = closes[i - 1] if i > 0 else None
        tr = true_range(highs[i], lows[i], previous_close)
        tr_values.append(tr)

    result = [None] * len(tr_values)

    if len(tr_values) < period:
        return result

    result[period - 1] = sum(tr_values[:period]) / period

    for i in range(period, len(tr_values)):
        result[i] = (
            result[i - 1] * (period - 1) + tr_values[i]
        ) / period

    return result


def main():
    api_key = os.environ.get("JQUANTS_API_KEY")

    if not api_key:
        raise RuntimeError("APIキーが設定されていません")

    # 日足データを取得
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

        all_rows.extend(result.get("data", []))

        next_key = result.get("pagination_key")
        if not next_key:
            break

        params["pagination_key"] = next_key

    if not all_rows:
        raise RuntimeError("データが取得できませんでした")

    all_rows.sort(key=lambda x: x["Date"])

    # 調整済み株価を読み込む
    dates = []
    codes = []
    opens = []
    highs = []
    lows = []
    closes = []
    volumes = []

    for row in all_rows:
        dates.append(row["Date"])
        codes.append(row["Code"])

        opens.append(to_number(row.get("AdjO")))
        highs.append(to_number(row.get("AdjH")))
        lows.append(to_number(row.get("AdjL")))
        closes.append(to_number(row.get("AdjC")))
        volumes.append(row.get("AdjVo"))

    if any(
        value is None
        for values in [opens, highs, lows, closes]
        for value in values
    ):
        raise RuntimeError("調整済み株価に空欄があります")

    # 指標を計算
    sma5 = moving_average(closes, 5)
    sma20 = moving_average(closes, 20)
    sma60 = moving_average(closes, 60)

    atr14 = atr_wilder(highs, lows, closes, 14)
    atr20 = atr_wilder(highs, lows, closes, 20)

    # CSVを作成
    columns = [
        "Date", "Code", "Open", "High", "Low", "Close", "Volume",
        "SMA5", "SMA20", "SMA60", "ATR14", "ATR20"
    ]

    with open(
        OUTPUT_FILE, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        for i in range(len(dates)):
            writer.writerow({
                "Date": dates[i],
                "Code": codes[i],
                "Open": opens[i],
                "High": highs[i],
                "Low": lows[i],
                "Close": closes[i],
                "Volume": volumes[i],
                "SMA5": sma5[i],
                "SMA20": sma20[i],
                "SMA60": sma60[i],
                "ATR14": atr14[i],
                "ATR20": atr20[i]
            })

    # 最終日の計算値を検証
    last = len(closes) - 1

    checks = {}

    for period, values in [
        (5, sma5), (20, sma20), (60, sma60)
    ]:
        expected = sum(closes[-period:]) / period
        checks[f"SMA{period}"] = math.isclose(
            values[last], expected,
            rel_tol=1e-9, abs_tol=1e-8
        )

    for period, values in [
        (14, atr14), (20, atr20)
    ]:
        tr = true_range(
            highs[last], lows[last], closes[last - 1]
        )

        expected = (
            values[last - 1] * (period - 1) + tr
        ) / period

        checks[f"ATR{period}"] = (
            values[last] > 0
            and math.isclose(
                values[last], expected,
                rel_tol=1e-9, abs_tol=1e-8
            )
        )

    print("日足データ・指標計算成功")
    print("銘柄コード:", STOCK_CODE)
    print("取得件数:", len(dates))
    print("開始日:", dates[0])
    print("最終日:", dates[-1])
    print("使用価格：調整済み株価")

    print("----- 最終日の計算値 -----")
    print("終値:", closes[last])
    print("SMA5:", sma5[last])
    print("SMA20:", sma20[last])
    print("SMA60:", sma60[last])
    print("ATR14:", atr14[last])
    print("ATR20:", atr20[last])

    print("----- 計算検証 -----")

    for name, result in checks.items():
        print(name, "OK" if result else "NG")

    if not all(checks.values()):
        raise RuntimeError("指標計算の検証に失敗しました")

    print("すべての計算検証に合格しました")
    print("CSV作成:", OUTPUT_FILE)
    print("CSV列:", ", ".join(columns))


if __name__ == "__main__":
    main()
