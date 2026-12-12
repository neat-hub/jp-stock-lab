import math
import os
import csv
import json
import urllib.request
import urllib.parse

API_URL = "https://api.jquants.com/v2/equities/bars/daily"
STOCK_CODE = "86970"
OUTPUT_FILE = "86970_daily.csv"


def to_number(value):
    """数値に変換する。空欄はNoneにする。"""
    if value is None or value == "":
        return None
    return float(value)


def moving_average(values, period):
    """単純移動平均（SMA）を計算する。"""
    result = []

    for i in range(len(values)):
        if i + 1 < period:
            result.append(None)
        else:
            window = values[i + 1 - period:i + 1]
            result.append(sum(window) / period)

    return result


def true_range(high, low, previous_close):
    """1日の値動きの大きさ（TR）を計算する。"""
    if previous_close is None:
        return high - low

    return max(
        high - low,
        abs(high - previous_close),
        abs(low - previous_close)
    )


def atr_wilder(highs, lows, closes, period):
    """Wilder方式のATRを計算する。"""
    tr_values = []

    for i in range(len(closes)):
        previous_close = closes[i - 1] if i > 0 else None

        tr = true_range(
            highs[i],
            lows[i],
            previous_close
        )
        tr_values.append(tr)

    atr_values = [None] * len(tr_values)

    if len(tr_values) < period:
        return atr_values

    # 最初のATRはTRの単純平均
    first_atr = sum(tr_values[:period]) / period
    atr_values[period - 1] = first_atr

    # 2回目以降はWilder方式で更新
    for i in range(period, len(tr_values)):
        atr_values[i] = (
            atr_values[i - 1] * (period - 1)
            + tr_values[i]
        ) / period

    return atr_values


def main():
    api_key = os.environ.get("JQUANTS_API_KEY")

    if not api_key:
        raise RuntimeError(
            "JQUANTS_API_KEY が設定されていません"
        )

    # J-Quantsから日足データを取得
    all_rows = []
    params = {"code": STOCK_CODE}

    while True:
        query = urllib.parse.urlencode(params)

        request = urllib.request.Request(
            f"{API_URL}?{query}",
            headers={"x-api-key": api_key}
        )

        with urllib.request.urlopen(
            request, timeout=60
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        all_rows.extend(result.get("data", []))

        next_key = result.get("pagination_key")

        if not next_key:
            break

        params["pagination_key"] = next_key

    if not all_rows:
        raise RuntimeError(
            "日足データが取得できませんでした"
        )

    # 日付順に並べる
    all_rows.sort(key=lambda x: x["Date"])

   # 調整済み株価データを読み込む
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

print("使用価格：株式分割等の調整済みデータ")

    if any(
        value is None
        for values in [opens, highs, lows, closes]
        for value in values
    ):
        raise RuntimeError(
            "株価データに空欄があります。計算を中止しました"
        )

    # テクニカル指標を計算
    sma5 = moving_average(closes, 5)
    sma20 = moving_average(closes, 20)
    sma60 = moving_average(closes, 60)

    atr14 = atr_wilder(highs, lows, closes, 14)
    atr20 = atr_wilder(highs, lows, closes, 20)

    # CSVに保存
    columns = [
        "Date", "Code",
        "Open", "High", "Low", "Close", "Volume",
        "SMA5", "SMA20", "SMA60",
        "ATR14", "ATR20"
    ]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns
        )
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
                "SMA5": (
                    round(sma5[i], 4)
                    if sma5[i] is not None else ""
                ),
                "SMA20": (
                    round(sma20[i], 4)
                    if sma20[i] is not None else ""
                ),
                "SMA60": (
                    round(sma60[i], 4)
                    if sma60[i] is not None else ""
                ),
                "ATR14": (
                    round(atr14[i], 4)
                    if atr14[i] is not None else ""
                ),
                "ATR20": (
                    round(atr20[i], 4)
                    if atr20[i] is not None else ""
                )
            })

    print("日足データ・指標計算成功")
    print("銘柄コード:", STOCK_CODE)
    print("取得件数:", len(dates))
    print("開始日:", dates[0])
    print("最終日:", dates[-1])
    print("SMA5: 計算完了")
    print("SMA20: 計算完了")
    print("SMA60: 計算完了")
    print("ATR14: 計算完了")
    print("ATR20: 計算完了")
    print("CSV作成:", OUTPUT_FILE)
    print("CSV列:", ", ".join(columns))
# 計算結果の妥当性チェック
last = len(closes) - 1

checks = {}

for period, values in [
    (5, sma5),
    (20, sma20),
    (60, sma60)
]:
    expected = sum(closes[-period:]) / period
    checks[f"SMA{period}"] = math.isclose(
        values[last], expected,
        rel_tol=1e-9, abs_tol=1e-8
    )

for period, values in [
    (14, atr14),
    (20, atr20)
]:
    previous_atr = values[last - 1]

    tr = true_range(
        highs[last],
        lows[last],
        closes[last - 1]
    )

    expected = (
        previous_atr * (period - 1) + tr
    ) / period

    checks[f"ATR{period}"] = (
        values[last] > 0
        and math.isclose(
            values[last], expected,
            rel_tol=1e-9, abs_tol=1e-8
        )
    )

print("----- 最終日の計算値 -----")
print("日付:", dates[last])
print("終値:", closes[last])
print("SMA5:", round(sma5[last], 4))
print("SMA20:", round(sma20[last], 4))
print("SMA60:", round(sma60[last], 4))
print("ATR14:", round(atr14[last], 4))
print("ATR20:", round(atr20[last], 4))

print("----- 計算検証 -----")

for name, result in checks.items():
    print(name, "OK" if result else "NG")

if not all(checks.values()):
    raise RuntimeError("指標計算の検証に失敗しました")

print("すべての計算検証に合格しました")

if __name__ == "__main__":
    main()
