import sqlite3

def init_db():
    conn = sqlite3.connect("risk_testing.db")
    cursor = conn.cursor()

    # 1. Market vs Front Office Curve Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS curve_market_data (
        quote_date DATE NOT NULL,
        tenor TEXT NOT NULL,
        tenor_years REAL NOT NULL,
        market_rate REAL NOT NULL,
        fo_rate REAL NOT NULL,
        rate_diff_bps REAL NOT NULL,
        PRIMARY KEY (quote_date, tenor)
    )
    """)

    # 2. IRS Trading Book Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS irs_trades (
        trade_id TEXT PRIMARY KEY,
        book_id TEXT NOT NULL,
        counterparty TEXT,
        notional REAL NOT NULL,
        pay_receive TEXT CHECK(pay_receive IN ('PAY', 'RECEIVE')),
        fixed_rate REAL NOT NULL,
        float_index TEXT NOT NULL,
        start_date DATE NOT NULL,
        maturity_date DATE NOT NULL,
        trading_book_pv REAL NOT NULL
    )
    """)

    # 3. Valuation & IPV Audit Results Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pricing_test_results (
        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        trade_id TEXT,
        model_pv REAL NOT NULL,
        trading_book_pv REAL NOT NULL,
        pv_difference REAL NOT NULL,
        percentage_diff REAL NOT NULL,
        pv01 REAL,
        status TEXT CHECK(status IN ('PASS', 'WARNING', 'FAIL')),
        FOREIGN KEY(trade_id) REFERENCES irs_trades(trade_id)
    )
    """)

    conn.commit()
    conn.close()
    print("✅ Database schema initialized successfully.")

if __name__ == "__main__":
    init_db()