
import os
import csv
import json
import math
import urllib.request
import urllib.parse
from datetime import date, datetime, timedelta, timezone

API_URL = "https://api.jquants.com/v2/equities/bars/daily"
STOCK_CODE = "86970"

DAILY_OUTPUT_FILE = "86970_daily.csv"
WEEKLY_OUTPUT_FILE = "86970_weekly.csv"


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


def calculate_ema(values, period):
    result = [None] * len(values)

    if len(values) < period:
        return result

    # 最初の期間分の単純平均を初期値にする
    result[period - 1] = sum(values[:period]) / period

    alpha = 2 / (period + 1)

    # それ以降は指数平滑方式で計算
    for i in range(period, len(values)):
        result[i] = (
            values[i] * alpha
            + result[i - 1] * (1 - alpha)
        )

    return result


def create_weekly_data(dates, codes, closes):
    # 日本時間で現在の週を判定する
    japan_timezone = timezone(timedelta(hours=9))
    japan_today = datetime.now(japan_timezone).date()
    current_week = japan_today.isocalendar()[:2]

    weekly_groups = {}

    # 日足をISO週（月曜日～日曜日）に分類する
    for i, date_text in enumerate(dates):
        trading_date = date.fromisoformat(date_text)
        iso = trading_date.isocalendar()
        week_key = (iso.year, iso.week)

        if week_key not in weekly_groups:
            weekly_groups[week_key] = []

        weekly_groups[week_key].append(i)

    weekly_data = []

    for week_key in sorted(weekly_groups):
        # 現在進行中の週は除外する
        if week_key >= current_week:
            continue

        indices = weekly_groups[week_key]

        # その週の最後の営業日のデータを採用
        last_index = indices[-1]

        last_trading_date = date.fromisoformat(dates[last_index])
        week_start = last_trading_date - timedelta(
            days=last_trading_date.weekday()
        )
        week_end = week_start + timedelta(days=6)

        weekly_data.append({
            "WeekStart": week_start.isoformat(),
            "WeekEnd": week_end.isoformat(),
            "Date": dates[last_index],
            "Code": codes[last_index],
            "Close": closes[last_index]
        })

    return weekly_data


def main():
    api_key = os.environ.get("JQUANTS_API_KEY")

    if not api_key:
        raise RuntimeError("APIキーが設定されていません")

    # --------------------------------
    # 1. 日足データを取得
    # --------------------------------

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

    # --------------------------------
    # 2. 調整済み株価を読み込む
    # --------------------------------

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

    # --------------------------------
    # 3. 日足指標を計算
    # --------------------------------

    sma5 = moving_average(closes, 5)
    sma20 = moving_average(closes, 20)
    sma60 = moving_average(closes, 60)

    atr14 = atr_wilder(highs, lows, closes, 14)
    atr20 = atr_wilder(highs, lows, closes, 20)

    # --------------------------------
    # 4. 日足CSVを作成
    # --------------------------------

    daily_columns = [
        "Date", "Code", "Open", "High", "Low", "Close", "Volume",
        "SMA5", "SMA20", "SMA60", "ATR14", "ATR20"
    ]

    with open(
        DAILY_OUTPUT_FILE, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=daily_columns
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
                "SMA5": sma5[i],
                "SMA20": sma20[i],
                "SMA60": sma60[i],
                "ATR14": atr14[i],
                "ATR20": atr20[i]
            })

    # --------------------------------
    # 5. 日足を週足に集約
    # --------------------------------

    weekly_data = create_weekly_data(
        dates,
        codes,
        closes
    )

    if not weekly_data:
        raise RuntimeError("週足データが作成できませんでした")

    weekly_closes = [
        row["Close"] for row in weekly_data
    ]

    # --------------------------------
    # 6. 週足EMA20・EMA40を計算
    # --------------------------------

    ema20 = calculate_ema(weekly_closes, 20)
    ema40 = calculate_ema(weekly_closes, 40)

    for i in range(len(weekly_data)):
        weekly_data[i]["EMA20"] = ema20[i]
        weekly_data[i]["EMA40"] = ema40[i]

    # --------------------------------
    # 7. 週足CSVを作成
    # --------------------------------

    weekly_columns = [
        "WeekStart",
        "WeekEnd",
        "Date",
        "Code",
        "Close",
        "EMA20",
        "EMA40"
    ]

    with open(
        WEEKLY_OUTPUT_FILE, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=weekly_columns
        )
        writer.writeheader()
        writer.writerows(weekly_data)

    # --------------------------------
    # 8. 日足指標の検証
    # --------------------------------

    last = len(closes) - 1

    checks = {}

    for period, values in [
        (5, sma5),
        (20, sma20),
        (60, sma60)
    ]:
        expected = sum(closes[-period:]) / period

        checks[f"SMA{period}"] = math.isclose(
            values[last],
            expected,
            rel_tol=1e-9,
            abs_tol=1e-8
        )

    for period, values in [
        (14, atr14),
        (20, atr20)
    ]:
        tr = true_range(
            highs[last],
            lows[last],
            closes[last - 1]
        )

        expected = (
            values[last - 1] * (period - 1) + tr
        ) / period

        checks[f"ATR{period}"] = (
            values[last] > 0
            and math.isclose(
                values[last],
                expected,
                rel_tol=1e-9,
                abs_tol=1e-8
            )
        )

    # --------------------------------
    # 9. 週足EMAの検証
    # --------------------------------

    for period, values in [
        (20, ema20),
        (40, ema40)
    ]:
        if len(weekly_closes) < period:
            checks[f"EMA{period}"] = False
            continue

        # 初期値の検証
        initial_expected = (
            sum(weekly_closes[:period]) / period
        )

        initial_ok = math.isclose(
            values[period - 1],
            initial_expected,
            rel_tol=1e-9,
            abs_tol=1e-8
        )

        # 最終日のEMA更新式を検証
        alpha = 2 / (period + 1)

        final_expected = (
            weekly_closes[-1] * alpha
            + values[-2] * (1 - alpha)
        )

        final_ok = math.isclose(
            values[-1],
            final_expected,
            rel_tol=1e-9,
            abs_tol=1e-8
        )

        checks[f"EMA{period}"] = initial_ok and final_ok

    # --------------------------------
    # 10. 実行結果を表示
    # --------------------------------

    print("日足・週足データと指標計算成功")
    print("銘柄コード:", STOCK_CODE)

    print("----- 日足データ -----")
    print("取得件数:", len(dates))
    print("開始日:", dates[0])
    print("最終日:", dates[-1])

    print("----- 日足の最終計算値 -----")
    print("終値:", closes[last])
    print("SMA5:", sma5[last])
    print("SMA20:", sma20[last])
    print("SMA60:", sma60[last])
    print("ATR14:", atr14[last])
    print("ATR20:", atr20[last])

    print("----- 週足データ -----")
    print("週足件数:", len(weekly_data))
    print("最終週の開始日:", weekly_data[-1]["WeekStart"])
    print("最終週の終了日:", weekly_data[-1]["WeekEnd"])
    print("最終営業日:", weekly_data[-1]["Date"])
    print("週足終値:", weekly_data[-1]["Close"])
    print("EMA20:", ema20[-1])
    print("EMA40:", ema40[-1])

    print("----- 計算検証 -----")

    for name, result in checks.items():
        print(name, "OK" if result else "NG")

    if not all(checks.values()):
        raise RuntimeError("指標計算の検証に失敗しました")

    print("すべての計算検証に合格しました")
    print("日足CSV作成:", DAILY_OUTPUT_FILE)
    print("週足CSV作成:", WEEKLY_OUTPUT_FILE)
    print("週足CSV列:", ", ".join(weekly_columns))


if __name__ == "__main__":
    main()
