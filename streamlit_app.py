"""
Personal Finance Dashboard (Streamlit)

Run with:  streamlit run streamlit_app.py
"""
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import finance_data as fd
from db import test_connection

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

st.set_page_config(page_title="Personal Finance", layout="wide", page_icon="💰")

ok, msg = test_connection()
if not ok:
    st.error(f"Could not connect to the database: {msg}\n\n"
             "Set FINANCE_DB_HOST / FINANCE_DB_USER / FINANCE_DB_PASSWORD / "
             "FINANCE_DB_NAME environment variables (see README).")
    st.stop()

years = fd.get_available_years()
if not years:
    st.warning("No data yet. Add some transactions and balances via the Tkinter app first.")
    st.stop()

st.sidebar.title("💰 Personal Finance")
selected_year = st.sidebar.selectbox("Year", years, index=0)
page = st.sidebar.radio(
    "View",
    ["Overview", "Account Breakdown", "Profit & Loss", "Budget vs Actual",
     "Year End Summary", "Trends & Insights", "Transactions"],
)

# ----------------------------------------------------------------
# OVERVIEW
# ----------------------------------------------------------------
if page == "Overview":
    st.title(f"Overview – {selected_year}")

    pnl = pd.DataFrame(fd.get_pnl(selected_year))
    balances = pd.DataFrame(fd.get_account_balances(year=selected_year))

    col1, col2, col3, col4 = st.columns(4)
    total_income = pnl["income"].sum() if not pnl.empty else 0
    total_expense = pnl["expense"].sum() if not pnl.empty else 0
    net = total_income - total_expense

    if not balances.empty:
        latest_month = balances["month"].max()
        latest = balances[balances["month"] == latest_month]
        assets = latest[latest["account_type"] == "Asset"]["balance"].sum()
        liabilities = latest[latest["account_type"] == "Liability"]["balance"].sum()
        net_worth = assets - liabilities
    else:
        net_worth = None

    col1.metric("Total Income (YTD)", f"£{total_income:,.0f}")
    col2.metric("Total Expense (YTD)", f"£{total_expense:,.0f}")
    col3.metric("Net Savings (YTD)", f"£{net:,.0f}", delta=f"{(net/total_income*100 if total_income else 0):.1f}% of income")
    col4.metric("Net Worth (latest)", f"£{net_worth:,.0f}" if net_worth is not None else "n/a")

    st.divider()

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Income vs Expense by Month")
        if not pnl.empty:
            pnl["month_name"] = pnl["month"].apply(lambda m: MONTH_NAMES[m - 1])
            fig = go.Figure()
            fig.add_bar(x=pnl["month_name"], y=pnl["income"], name="Income", marker_color="#2ca02c")
            fig.add_bar(x=pnl["month_name"], y=pnl["expense"], name="Expense", marker_color="#d62728")
            fig.update_layout(barmode="group", height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No transactions for this year yet.")

    with c2:
        st.subheader("Net Worth Trend")
        nw = pd.DataFrame(fd.get_net_worth_by_month(selected_year))
        if not nw.empty:
            nw["month_name"] = nw["month"].apply(lambda m: MONTH_NAMES[m - 1])
            fig = px.line(nw, x="month_name", y="net_worth", markers=True)
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No account balances recorded for this year yet.")

# ----------------------------------------------------------------
# ACCOUNT BREAKDOWN
# ----------------------------------------------------------------
elif page == "Account Breakdown":
    st.title(f"Account Breakdown – {selected_year}")

    balances = pd.DataFrame(fd.get_account_balances(year=selected_year))
    if balances.empty:
        st.info("No balances recorded for this year. Add month-end balances via the Tkinter app.")
    else:
        acc_type = st.radio("Account type", ["Asset", "Liability"], horizontal=True)
        subset = balances[balances["account_type"] == acc_type]
        latest_month = subset["month"].max()

        c1, c2 = st.columns([1, 1.3])
        with c1:
            st.subheader(f"{acc_type} balances (month {latest_month})")
            latest = subset[subset["month"] == latest_month][["account_name", "balance"]]
            latest = latest.sort_values("balance", ascending=False)
            fig = px.pie(latest, names="account_name", values="balance", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(latest.set_index("account_name"), use_container_width=True)

        with c2:
            st.subheader(f"{acc_type} balances over the year")
            pivot = subset.pivot(index="month", columns="account_name", values="balance")
            pivot.index = [MONTH_NAMES[m - 1] for m in pivot.index]
            fig = px.line(pivot, markers=True)
            fig.update_layout(height=420)
            st.plotly_chart(fig, use_container_width=True)

# ----------------------------------------------------------------
# PROFIT & LOSS
# ----------------------------------------------------------------
elif page == "Profit & Loss":
    st.title(f"Profit & Loss – {selected_year}")

    pnl = pd.DataFrame(fd.get_pnl(selected_year))
    if pnl.empty:
        st.info("No transactions for this year yet.")
    else:
        pnl["month_name"] = pnl["month"].apply(lambda m: MONTH_NAMES[m - 1])
        pnl["net"] = pnl["income"] - pnl["expense"]

        fig = go.Figure()
        fig.add_bar(x=pnl["month_name"], y=pnl["income"], name="Income", marker_color="#2ca02c")
        fig.add_bar(x=pnl["month_name"], y=-pnl["expense"], name="Expense", marker_color="#d62728")
        fig.add_scatter(x=pnl["month_name"], y=pnl["net"], name="Net", mode="lines+markers", line_color="black")
        fig.update_layout(barmode="relative", height=400, title="Monthly P&L")
        st.plotly_chart(fig, use_container_width=True)

        st.metric("Annual Net (Income − Expense)", f"£{pnl['net'].sum():,.0f}")

        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Income by category")
            income_cat = pd.DataFrame(fd.get_pnl_by_category(selected_year, "Income"))
            if not income_cat.empty:
                st.plotly_chart(px.bar(income_cat, x="account_name", y="total"), use_container_width=True)
        with c2:
            st.subheader("Expense by category")
            expense_cat = pd.DataFrame(fd.get_pnl_by_category(selected_year, "Expense"))
            if not expense_cat.empty:
                st.plotly_chart(px.bar(expense_cat, x="account_name", y="total"), use_container_width=True)

# ----------------------------------------------------------------
# BUDGET VS ACTUAL
# ----------------------------------------------------------------
elif page == "Budget vs Actual":
    st.title(f"Budget vs Actual – {selected_year}")

    bva = pd.DataFrame(fd.get_budget_vs_actual(selected_year))
    if bva.empty or bva["budget"].sum() == 0:
        st.info("No budgets set for this year yet. Insert rows into the `budgets` table "
                "(account_id, year, month or NULL for the whole year, monthly_amount).")
    else:
        summary = bva.groupby(["account_name", "account_type"], as_index=False)[["budget", "actual"]].sum()
        summary["variance"] = summary["actual"] - summary["budget"]

        acc_type = st.radio("Account type", ["Expense", "Income"], horizontal=True)
        s = summary[summary["account_type"] == acc_type].sort_values("variance", ascending=False)

        fig = go.Figure()
        fig.add_bar(x=s["account_name"], y=s["budget"], name="Budget", marker_color="#7f7f7f")
        fig.add_bar(x=s["account_name"], y=s["actual"], name="Actual", marker_color="#1f77b4")
        fig.update_layout(barmode="group", height=400)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(s.set_index("account_name"), use_container_width=True)

        st.subheader("Monthly trend for a category")
        chosen = st.selectbox("Category", sorted(bva[bva["account_type"] == acc_type]["account_name"].unique()))
        detail = bva[bva["account_name"] == chosen].sort_values("month")
        detail["month_name"] = detail["month"].apply(lambda m: MONTH_NAMES[m - 1])
        fig2 = go.Figure()
        fig2.add_bar(x=detail["month_name"], y=detail["actual"], name="Actual")
        fig2.add_scatter(x=detail["month_name"], y=detail["budget"], name="Budget", mode="lines+markers")
        st.plotly_chart(fig2, use_container_width=True)

# ----------------------------------------------------------------
# YEAR END SUMMARY
# ----------------------------------------------------------------
elif page == "Year End Summary":
    st.title("Year End Summary")

    rows = []
    for y in years:
        balances = pd.DataFrame(fd.get_account_balances(year=y))
        pnl = pd.DataFrame(fd.get_pnl(y))
        if not balances.empty:
            dec = balances[balances["month"] == balances["month"].max()]
            assets = dec[dec["account_type"] == "Asset"]["balance"].sum()
            liabilities = dec[dec["account_type"] == "Liability"]["balance"].sum()
        else:
            assets = liabilities = 0
        income = pnl["income"].sum() if not pnl.empty else 0
        expense = pnl["expense"].sum() if not pnl.empty else 0
        rows.append({
            "Year": y, "Assets": assets, "Liabilities": liabilities,
            "Net Worth": assets - liabilities,
            "Income": income, "Expense": expense, "Net Savings": income - expense,
        })
    df = pd.DataFrame(rows).sort_values("Year")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Net Worth by Year")
        st.plotly_chart(px.bar(df, x="Year", y="Net Worth", text_auto=".2s"), use_container_width=True)
    with c2:
        st.subheader("Income vs Expense by Year")
        fig = go.Figure()
        fig.add_bar(x=df["Year"], y=df["Income"], name="Income", marker_color="#2ca02c")
        fig.add_bar(x=df["Year"], y=df["Expense"], name="Expense", marker_color="#d62728")
        fig.update_layout(barmode="group")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Year-on-year change")
    df["Net Worth Growth"] = df["Net Worth"].diff()
    df["Savings Rate %"] = (df["Net Savings"] / df["Income"] * 100).round(1)
    st.dataframe(df.set_index("Year"), use_container_width=True)

# ----------------------------------------------------------------
# TRENDS & INSIGHTS
# ----------------------------------------------------------------
elif page == "Trends & Insights":
    st.title(f"Trends & Insights – {selected_year}")

    pnl = pd.DataFrame(fd.get_pnl(selected_year))
    if pnl.empty:
        st.info("No transactions for this year yet.")
    else:
        pnl["month_name"] = pnl["month"].apply(lambda m: MONTH_NAMES[m - 1])
        pnl["savings_rate"] = ((pnl["income"] - pnl["expense"]) / pnl["income"].replace(0, pd.NA) * 100)

        st.subheader("Savings rate by month")
        st.plotly_chart(px.bar(pnl, x="month_name", y="savings_rate"), use_container_width=True)

        st.subheader("Top expense categories (this year)")
        expense_cat = pd.DataFrame(fd.get_pnl_by_category(selected_year, "Expense")).sort_values("total", ascending=False)
        if not expense_cat.empty:
            st.plotly_chart(px.treemap(expense_cat, path=["account_name"], values="total"), use_container_width=True)

        st.subheader("3-month rolling average spend")
        pnl_sorted = pnl.sort_values("month")
        pnl_sorted["rolling_expense"] = pnl_sorted["expense"].rolling(3, min_periods=1).mean()
        st.plotly_chart(px.line(pnl_sorted, x="month_name", y="rolling_expense", markers=True),
                         use_container_width=True)

        st.subheader("Biggest single transactions this year")
        txns = pd.DataFrame(fd.get_transactions(year=selected_year, limit=2000))
        if not txns.empty:
            top = txns.sort_values("amount", ascending=False).head(10)
            st.dataframe(top[["txn_date", "delta", "dr_account", "description", "amount"]], use_container_width=True)

# ----------------------------------------------------------------
# TRANSACTIONS
# ----------------------------------------------------------------
elif page == "Transactions":
    st.title(f"Transactions – {selected_year}")
    month = st.selectbox("Month", ["All"] + MONTH_NAMES)
    month_num = None if month == "All" else MONTH_NAMES.index(month) + 1
    txns = pd.DataFrame(fd.get_transactions(year=selected_year, month=month_num, limit=2000))
    if txns.empty:
        st.info("No transactions found.")
    else:
        st.dataframe(txns, use_container_width=True, height=600)
        st.download_button("Download as CSV", txns.to_csv(index=False), file_name=f"transactions_{selected_year}.csv")
