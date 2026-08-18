# IRS Risk-Based Price Testing (RBPT) & IPV Engine

An Independent Price Verification (IPV) pipeline for Interest Rate Swap (IRS) portfolios, comparing Front Office trade valuations against live market yield curves derived via Yahoo Finance.

## Core Features
* **Live Curve Ingestion**: Fetches market benchmarks and constructs zero yield curves.
* **Valuation & Variance Engine**: Computes Present Value (PV) differences between FO Marks(generated randomly) and market rates.
* **Audit Dashboard**: Streamlit interface displaying curve overlays, tenor deviations, and trade-level breach alerts.


**Live Interactive Demo:** [Launch IRS Price Testing Dashboard](https://irs-rbpt-ryp2camkymidwxinrh79vd.streamlit.app/)
## Repository Structure
* `engine.py` - Fetches live data, executes pricing logic, and outputs PV differences.
* `db_setup.py` - Initializes SQLite schema (`risk_testing.db`) for trade and curve storage.
* `app.py` - Streamlit risk dashboard.

## Quickstart
```bash
# Install dependencies
pip install -r requirements.txt

# Run data pipeline
python engine.py

# Launch dashboard
streamlit run app.py