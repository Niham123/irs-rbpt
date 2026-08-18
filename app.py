import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="IRS Risk-Based Price Testing", layout="wide")

st.title("🛡️ IRS Independent Price Verification & Curve Analytics")
st.markdown("---")

def load_data():
    conn = sqlite3.connect("risk_testing.db")
    df_curve = pd.read_sql_query("SELECT * FROM curve_market_data ORDER BY tenor_years", conn)
    query_trades = """
    SELECT 
        t.book_id, r.trade_id, t.notional, t.pay_receive, t.fixed_rate,
        r.trading_book_pv, r.model_pv, r.pv_difference, r.percentage_diff, r.pv01, r.status
    FROM pricing_test_results r
    JOIN irs_trades t ON r.trade_id = t.trade_id
    """
    df_trades = pd.read_sql_query(query_trades, conn)
    conn.close()
    return df_curve, df_trades

df_curve, df_trades = load_data()

# Metric Summary Cards
st.subheader("📈 Yield Curve & Portfolio Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg Curve Spread", f"{df_curve['rate_diff_bps'].mean():.2f} bps")
c2.metric("Max Tenor Spread", f"{df_curve['rate_diff_bps'].abs().max():.2f} bps")
c3.metric("Total Net PV Variance", f"${df_trades['pv_difference'].sum():,.2f}")
c4.metric("Breaches (FAIL)", len(df_trades[df_trades['status'] == 'FAIL']), delta_color="inverse")

# Section 1: Yield Curves
col_c1, col_c2 = st.columns(2)
with col_c1:
    fig_curves = go.Figure()
    fig_curves.add_trace(go.Scatter(x=df_curve['tenor'], y=df_curve['market_rate']*100, mode='lines+markers', name='Market Curve (MO)', line=dict(color='blue', width=3)))
    fig_curves.add_trace(go.Scatter(x=df_curve['tenor'], y=df_curve['fo_rate']*100, mode='lines+markers', name='Front Office Curve (FO)', line=dict(color='orange', width=3, dash='dash')))
    fig_curves.update_layout(title="Zero Yield Curves (%)", xaxis_title="Tenor", yaxis_title="Rate (%)")
    st.plotly_chart(fig_curves, use_container_width=True)

with col_c2:
    fig_diff = px.bar(df_curve, x="tenor", y="rate_diff_bps", title="Rate Deviation by Tenor (FO - Market in bps)", color="rate_diff_bps", color_continuous_scale="RdBu_r")
    st.plotly_chart(fig_diff, use_container_width=True)

st.markdown("---")

# Section 2: Trade PV Variances
st.subheader("📊 Trade PV Deviations & Audit Log")
col_p1, col_p2 = st.columns(2)
with col_p1:
    fig_book = px.bar(df_trades, x="book_id", y="pv_difference", color="status", title="PV Variance by Trading Book ($)", color_discrete_map={'PASS':'green', 'WARNING':'orange', 'FAIL':'red'}, barmode="group")
    st.plotly_chart(fig_book, use_container_width=True)

with col_p2:
    fig_scatter = px.scatter(df_trades, x="pv01", y="pv_difference", color="status", size="notional", title="PV Difference vs. PV01 Sensitivity", color_discrete_map={'PASS':'green', 'WARNING':'orange', 'FAIL':'red'})
    st.plotly_chart(fig_scatter, use_container_width=True)

# Audit Table
status_filter = st.multiselect("Filter Verification Status", ['PASS', 'WARNING', 'FAIL'], default=['FAIL', 'WARNING', 'PASS'])
st.dataframe(df_trades[df_trades['status'].isin(status_filter)].style.format({
    'notional': '${:,.0f}', 'trading_book_pv': '${:,.2f}', 'model_pv': '${:,.2f}',
    'pv_difference': '${:,.2f}', 'percentage_diff': '{:.4f}%', 'pv01': '${:,.2f}'
}), use_container_width=True)