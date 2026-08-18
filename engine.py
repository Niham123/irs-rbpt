import sqlite3
import pandas as pd
import numpy as np
import datetime
import time
from scipy.interpolate import interp1d
import yfinance as yf

conn = sqlite3.connect("risk_testing.db")
cursor = conn.cursor()

# ---------------------------------------------------------
# 1. FETCH LIVE MARKET RATES VIA YFINANCE
# ---------------------------------------------------------
def fetch_live_market_curve():
    tenors = ['1M', '3M', '6M', '1Y', '2Y', '5Y', '7Y', '10Y']
    tenor_years = [1/12, 3/12, 0.5, 1.0, 2.0, 5.0, 7.0, 10.0]
    
    try:
        tickers = yf.Tickers('^IRX ^FVX ^TNX ^TYX')
        r_3m = tickers.tickers['^IRX'].history(period='1d')['Close'].iloc[-1] / 100.0
        r_5y = tickers.tickers['^FVX'].history(period='1d')['Close'].iloc[-1] / 100.0
        r_10y = tickers.tickers['^TNX'].history(period='1d')['Close'].iloc[-1] / 100.0
        r_30y = tickers.tickers['^TYX'].history(period='1d')['Close'].iloc[-1] / 100.0
        
        known_t = [0.25, 5.0, 10.0, 30.0]
        known_r = [r_3m, r_5y, r_10y, r_30y]
        interp_func = interp1d(known_t, known_r, fill_value="extrapolate")
        market_rates = [float(interp_func(t)) for t in tenor_years]
        print("✅ Live market rates fetched via Yahoo Finance.")
    except Exception as e:
        print(f"⚠️ Fallback to baseline yield curve: {e}")
        market_rates = [0.0532, 0.0528, 0.0515, 0.0485, 0.0435, 0.0395, 0.0385, 0.0380]
        
    return tenors, tenor_years, market_rates

tenors, tenor_years, market_rates = fetch_live_market_curve()

# ---------------------------------------------------------
# 2. GENERATE RANDOM FRONT OFFICE RATES AT EACH RUN
# ---------------------------------------------------------
np.random.seed(int(time.time()))

fo_rates = []
curve_data = []
today_str = datetime.date.today().strftime('%Y-%m-%d')

for i in range(len(tenors)):
    spread_bps = float(np.random.uniform(-25.0, 25.0))
    fo_r = market_rates[i] + (spread_bps / 10000.0)
    fo_rates.append(fo_r)
    
    diff_bps = round((fo_r - market_rates[i]) * 10000, 2)
    curve_data.append((today_str, tenors[i], tenor_years[i], market_rates[i], fo_r, diff_bps))

cursor.execute("DELETE FROM curve_market_data")
cursor.executemany("""
INSERT INTO curve_market_data (quote_date, tenor, tenor_years, market_rate, fo_rate, rate_diff_bps)
VALUES (?, ?, ?, ?, ?, ?)
""", curve_data)
conn.commit()

# ---------------------------------------------------------
# 3. GENERATE IRS TRADES & VALUATIONS
# ---------------------------------------------------------
mkt_interp = interp1d(tenor_years, market_rates, fill_value="extrapolate")
fo_interp = interp1d(tenor_years, fo_rates, fill_value="extrapolate")

num_trades = 30
books = ['RATES_FLOW_USD', 'EXOTICS_DESK', 'ALM_HEDGE']
trades = []

for i in range(1, num_trades + 1):
    trade_id = f"IRS-2026-{i:03d}"
    book_id = str(np.random.choice(books))
    notional = float(np.random.choice([10, 25, 50, 100])) * 1_000_000
    side = str(np.random.choice(['PAY', 'RECEIVE']))
    t_yrs = int(np.random.choice([1, 2, 3, 5, 7, 10]))
    
    start_date = datetime.date.today()
    maturity_date = start_date + datetime.timedelta(days=int(365.25 * t_yrs))
    
    fo_r = float(fo_interp(t_yrs))
    fixed_rate = round(fo_r + float(np.random.uniform(-0.002, 0.002)), 4)
    
    df_fo = np.exp(-fo_r * t_yrs)
    direction = 1.0 if side == 'RECEIVE' else -1.0
    noise = float(np.random.normal(0, notional * 0.0005))
    fo_pv = round((fo_r - fixed_rate) * notional * t_yrs * df_fo * direction + noise, 2)
    
    trades.append((
        trade_id, book_id, 'CITI_NY', notional, side, fixed_rate, 
        'SOFR', start_date.strftime('%Y-%m-%d'), maturity_date.strftime('%Y-%m-%d'), fo_pv
    ))

cursor.execute("DELETE FROM irs_trades")
cursor.executemany("""
INSERT INTO irs_trades VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", trades)
conn.commit()

# ---------------------------------------------------------
# 4. CALCULATE IPV DEVIATIONS AGAINST MARKET CURVE
# ---------------------------------------------------------
df_trades = pd.read_sql_query("SELECT * FROM irs_trades", conn)
cursor.execute("DELETE FROM pricing_test_results")

results = []
for _, row in df_trades.iterrows():
    d1 = datetime.datetime.strptime(row['start_date'], '%Y-%m-%d')
    d2 = datetime.datetime.strptime(row['maturity_date'], '%Y-%m-%d')
    t = max((d2 - d1).days / 365.25, 0.25)
    
    mkt_r = float(mkt_interp(t))
    df_mkt = np.exp(-mkt_r * t)
    
    direction = 1.0 if row['pay_receive'] == 'RECEIVE' else -1.0
    model_pv = round((mkt_r - row['fixed_rate']) * row['notional'] * t * df_mkt * direction, 2)
    pv01 = round(row['notional'] * 0.0001 * t * df_mkt, 2)
    
    pv_diff = model_pv - row['trading_book_pv']
    pct_diff = (pv_diff / row['notional']) * 100
    
    if abs(pv_diff) > 25000:
        status = 'FAIL'
    elif abs(pv_diff) > 10000:
        status = 'WARNING'
    else:
        status = 'PASS'
        
    results.append((row['trade_id'], model_pv, row['trading_book_pv'], pv_diff, pct_diff, pv01, status))

cursor.executemany("""
INSERT INTO pricing_test_results (trade_id, model_pv, trading_book_pv, pv_difference, percentage_diff, pv01, status)
VALUES (?, ?, ?, ?, ?, ?, ?)
""", results)

conn.commit()
conn.close()
print("✅ Pipeline run complete: Database updated with live rates, FO curve, and IPV results.")