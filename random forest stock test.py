from io import StringIO
import numpy as np
import pandas as pd
import requests
import yfinance as yf
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import precision_score


def get_sp500_tickers():
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    headers = {"User-Agent": "SP500RandomForestResearch/1.0 (educational project)"}

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        tables = pd.read_html(StringIO(response.text))
        df = tables[0]
        return df["Symbol"].str.replace(".", "-", regex=False).tolist()
    except Exception as exc:
        print(f"Warning: Could not fetch S&P 500 list ({exc}). Using fallback tickers.")
        return ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "BRK-B", "JPM", "XOM", "UNH"]


def download_close_series(ticker, start_date="2015-01-01"):
    df = yf.download(ticker, start=start_date, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df["Close"].copy()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    return close.dropna()


def prepare_market_context(start_date="2015-01-01"):
    gspc_close = download_close_series("^GSPC", start_date=start_date)
    vix_close = download_close_series("^VIX", start_date=start_date)

    market = pd.DataFrame(index=gspc_close.index)
    market["Mkt_Close"] = gspc_close
    market["Mkt_Ratio_20"] = gspc_close / gspc_close.rolling(20).mean()
    market["Mkt_Ratio_60"] = gspc_close / gspc_close.rolling(60).mean()
    market["Mkt_Ret_5"] = gspc_close.pct_change(5)
    market["Mkt_Ret_20"] = gspc_close.pct_change(20)

    vix_aligned = vix_close.reindex(market.index).ffill()
    market["VIX_Level"] = vix_aligned
    market["VIX_Ratio_20"] = vix_aligned / vix_aligned.rolling(20).mean()

    return market


def prepare_data(ticker, market_df, start_date="2015-01-01"):
    df = yf.download(ticker, start=start_date, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)

    # Target: 1 if tomorrow's Close > today's Close, else 0
    df["Tomorrow"] = df["Close"].shift(-1)
    df["Target"] = (df["Tomorrow"] > df["Close"]).astype(int)

    horizons = [2, 5, 20, 60, 250]
    predictors: list[str] = []

    for horizon in horizons:
        rolling_averages = df["Close"].rolling(horizon).mean()
        ratio_col = f"Close_Ratio_{horizon}"
        df[ratio_col] = df["Close"] / rolling_averages

        trend_col = f"Trend_{horizon}"
        df[trend_col] = df["Target"].shift(1).rolling(horizon).sum()

        predictors.extend([ratio_col, trend_col])

    df["Daily_Return"] = df["Close"].pct_change()
    df["Volatility_10"] = df["Daily_Return"].rolling(10).std()
    df["Volume_Ratio_10"] = df["Volume"] / df["Volume"].rolling(10).mean()
    predictors.extend(["Volatility_10", "Volume_Ratio_10"])

    # Join benchmark and volatility regime features on trading date
    market_cols: list[str] = [
        "Mkt_Ratio_20",
        "Mkt_Ratio_60",
        "Mkt_Ret_5",
        "Mkt_Ret_20",
        "VIX_Level",
        "VIX_Ratio_20",
    ]
    df = df.join(market_df.loc[:, market_cols], how="left")
    df.loc[:, market_cols] = df.loc[:, market_cols].ffill()

    # Relative strength: stock return minus S&P 500 return over 5 and 20 days
    df["Stock_Ret_5"] = df["Close"].pct_change(5)
    df["Stock_Ret_20"] = df["Close"].pct_change(20)
    df["Rel_Strength_5"] = df["Stock_Ret_5"] - df["Mkt_Ret_5"]
    df["Rel_Strength_20"] = df["Stock_Ret_20"] - df["Mkt_Ret_20"]

    predictors.extend(market_cols + ["Rel_Strength_5", "Rel_Strength_20"])

    latest_row = df.iloc[[-1]].copy()
    df = df.dropna().copy()
    return df, latest_row, predictors


def evaluate_backtest(data, model, predictors, start=1000, step=250, threshold=0.60):
    frames = []

    for i in range(start, data.shape[0], step):
        train = data.iloc[0:i].copy()
        test = data.iloc[i : (i + step)].copy()

        train_x = train.loc[:, predictors]
        test_x = test.loc[:, predictors]

        model.fit(train_x, train["Target"])
        probs = model.predict_proba(test_x)[:, 1]
        preds = (probs >= threshold).astype(int)

        # Next-day simple return aligned to signal date t
        next_ret = test["Close"].shift(-1) / test["Close"] - 1.0

        window_df = pd.DataFrame(
            {
                "Target": test["Target"],
                "Predictions": preds,
                "Next_Ret": next_ret,
                "Strategy_Ret": np.where(preds == 1, next_ret, 0.0),
            },
            index=test.index,
        ).dropna(subset=["Next_Ret"])

        frames.append(window_df)

    results = pd.concat(frames)
    trades = results[results["Predictions"] == 1]

    avg_trade_ret = trades["Next_Ret"].mean() if len(trades) > 0 else 0.0
    avg_all_days_ret = results["Next_Ret"].mean()
    cum_strategy = (1.0 + results["Strategy_Ret"]).prod() - 1.0
    cum_buy_hold = (1.0 + results["Next_Ret"]).prod() - 1.0

    return results, {
        "trades": len(trades),
        "avg_trade_ret": avg_trade_ret,
        "avg_all_days_ret": avg_all_days_ret,
        "cum_strategy": cum_strategy,
        "cum_buy_hold": cum_buy_hold,
    }


if __name__ == "__main__":
    sp500_tickers = get_sp500_tickers()
    #sample_tickers = sp500_tickers[:3]
    sample_tickers = ["AAPL", "NVDA"]
    market_context = prepare_market_context(start_date="2015-01-01")

    rf_model = RandomForestClassifier(
        n_estimators=200,
        min_samples_split=50,
        random_state=42,
        n_jobs=-1,
    )

    for ticker in sample_tickers:
        print(f"\n--- Analyzing {ticker} ---")
        data, latest_row, predictors = prepare_data(ticker, market_context, start_date="2015-01-01")
        results, metrics = evaluate_backtest(data, rf_model, predictors, threshold=0.60)
        buy_signals = metrics["trades"]

        if buy_signals > 0:
            precision = precision_score(results["Target"], results["Predictions"])
            print(
                f"Backtest Buy Signals: {buy_signals} | Precision: {precision:.2%} | "
                f"Avg Trade Ret: {metrics['avg_trade_ret']:.2%} vs All Days: {metrics['avg_all_days_ret']:.2%} | "
                f"Cum Strategy: {metrics['cum_strategy']:.2%} vs Buy & Hold: {metrics['cum_buy_hold']:.2%}"
            )
        else:
            print("No high-confidence buy signals triggered in backtest.")

        rf_model.fit(data.loc[:, predictors], data["Target"])
        next_day_prob = rf_model.predict_proba(latest_row.loc[:, predictors])[0][1]
        signal = "BUY (Up)" if next_day_prob >= 0.60 else "HOLD / NO TRADE"
        print(f"Next Trading Day Up-Probability: {next_day_prob:.2%} -> Signal: {signal}")