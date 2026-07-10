"""
Shared data-access functions for the personal finance apps.
Keeping all SQL in one place means the Streamlit and Tkinter apps
always agree on the schema and business logic.
"""
from datetime import date
from dateutil.relativedelta import relativedelta

from db import get_cursor

# ------------------------------------------------------------------
# Accounts
# ------------------------------------------------------------------

def get_accounts(account_type: str | None = None, active_only: bool = True):
    sql = "SELECT * FROM accounts WHERE 1=1"
    params = []
    if account_type:
        sql += " AND account_type = %s"
        params.append(account_type)
    if active_only:
        sql += " AND is_active = TRUE"
    sql += " ORDER BY account_name"
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def add_account(name: str, account_type: str) -> int:
    with get_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO accounts (account_name, account_type) VALUES (%s, %s)",
            (name, account_type),
        )
        return cur.lastrowid


def get_account_name_map() -> dict:
    """{lowercased account_name: account_id} for quick bulk-import lookups."""
    with get_cursor() as cur:
        cur.execute("SELECT account_id, account_name FROM accounts")
        return {r["account_name"].strip().lower(): r["account_id"] for r in cur.fetchall()}


# ------------------------------------------------------------------
# Transactions
# ------------------------------------------------------------------

def add_transaction(txn_date: date, delta: str, cr_account_id: int,
                     dr_account_id: int, amount: float,
                     type_: str = "", description: str = "") -> int:
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO transactions
               (txn_date, delta, cr_account_id, dr_account_id, type, description, amount)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (txn_date, delta, cr_account_id, dr_account_id, type_, description, amount),
        )
        return cur.lastrowid


def bulk_insert_transactions(rows: list[dict]) -> int:
    """Bulk insert for Excel/CSV import. Each dict needs: txn_date, delta,
    cr_account_id, dr_account_id, amount, and optionally type, description."""
    if not rows:
        return 0
    for r in rows:
        r.setdefault("type", "")
        r.setdefault("description", "")
    with get_cursor(commit=True) as cur:
        cur.executemany(
            """INSERT INTO transactions
               (txn_date, delta, cr_account_id, dr_account_id, type, description, amount)
               VALUES (%(txn_date)s, %(delta)s, %(cr_account_id)s, %(dr_account_id)s,
                       %(type)s, %(description)s, %(amount)s)""",
            rows,
        )
        return len(rows)


def get_transactions(year: int | None = None, month: int | None = None, limit: int = 500):
    sql = """
        SELECT t.transaction_id, t.txn_date, t.delta,
               cr.account_name AS cr_account, dr.account_name AS dr_account,
               t.type, t.description, t.amount
        FROM transactions t
        JOIN accounts cr ON cr.account_id = t.cr_account_id
        JOIN accounts dr ON dr.account_id = t.dr_account_id
        WHERE 1=1
    """
    params = []
    if year:
        sql += " AND t.year = %s"
        params.append(year)
    if month:
        sql += " AND t.month = %s"
        params.append(month)
    sql += " ORDER BY t.txn_date DESC, t.transaction_id DESC LIMIT %s"
    params.append(limit)
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def delete_transaction(transaction_id: int):
    with get_cursor(commit=True) as cur:
        cur.execute("DELETE FROM transactions WHERE transaction_id = %s", (transaction_id,))


def get_available_years():
    with get_cursor() as cur:
        cur.execute("""
            SELECT DISTINCT year FROM (
                SELECT year FROM transactions
                UNION SELECT year FROM account_balances
            ) t ORDER BY year DESC
        """)
        return [r["year"] for r in cur.fetchall()]


# ------------------------------------------------------------------
# Recurring payments
# ------------------------------------------------------------------

def get_recurring_payments(active_only: bool = True):
    sql = """
        SELECT r.*, cr.account_name AS cr_account, dr.account_name AS dr_account
        FROM recurring_payments r
        JOIN accounts cr ON cr.account_id = r.cr_account_id
        JOIN accounts dr ON dr.account_id = r.dr_account_id
        WHERE 1=1
    """
    if active_only:
        sql += " AND r.is_active = TRUE"
    sql += " ORDER BY r.sort_order, r.name"
    with get_cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def add_recurring_payment(name, delta, cr_account_id, dr_account_id, amount,
                           frequency="Monthly", day_of_month=None,
                           type_="", description="") -> int:
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO recurring_payments
               (name, delta, cr_account_id, dr_account_id, type, description,
                amount, frequency, day_of_month)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (name, delta, cr_account_id, dr_account_id, type_, description,
             amount, frequency, day_of_month),
        )
        return cur.lastrowid


def update_recurring_payment(recurring_id, **fields):
    if not fields:
        return
    cols = ", ".join(f"{k} = %s" for k in fields)
    with get_cursor(commit=True) as cur:
        cur.execute(
            f"UPDATE recurring_payments SET {cols} WHERE recurring_id = %s",
            (*fields.values(), recurring_id),
        )


def deactivate_recurring_payment(recurring_id):
    update_recurring_payment(recurring_id, is_active=False)


def apply_recurring_payment(recurring_id: int, txn_date: date, amount: float | None = None):
    """One-click: log a transaction from a recurring payment template."""
    with get_cursor() as cur:
        cur.execute("SELECT * FROM recurring_payments WHERE recurring_id = %s", (recurring_id,))
        rp = cur.fetchone()
    if not rp:
        raise ValueError("Recurring payment not found")
    return add_transaction(
        txn_date=txn_date,
        delta=rp["delta"],
        cr_account_id=rp["cr_account_id"],
        dr_account_id=rp["dr_account_id"],
        amount=amount if amount is not None else rp["amount"],
        type_=rp["type"] or "",
        description=rp["description"] or rp["name"],
    )


# ------------------------------------------------------------------
# Account balances (month-end)
# ------------------------------------------------------------------

def upsert_account_balance(account_id: int, year: int, month: int, balance: float):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO account_balances (account_id, year, month, balance)
               VALUES (%s,%s,%s,%s)
               ON DUPLICATE KEY UPDATE balance = VALUES(balance)""",
            (account_id, year, month, balance),
        )


def get_account_balances(year: int | None = None, account_type: str | None = None):
    sql = """
        SELECT ab.*, a.account_name, a.account_type
        FROM account_balances ab
        JOIN accounts a ON a.account_id = ab.account_id
        WHERE 1=1
    """
    params = []
    if year:
        sql += " AND ab.year = %s"
        params.append(year)
    if account_type:
        sql += " AND a.account_type = %s"
        params.append(account_type)
    sql += " ORDER BY a.account_name, ab.year, ab.month"
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def get_net_worth_by_month(year: int):
    """Net worth (Assets - Liabilities) for each month-end in a year."""
    with get_cursor() as cur:
        cur.execute("""
            SELECT ab.month,
                   SUM(CASE WHEN a.account_type = 'Asset' THEN ab.balance ELSE 0 END)
                     - SUM(CASE WHEN a.account_type = 'Liability' THEN ab.balance ELSE 0 END) AS net_worth
            FROM account_balances ab
            JOIN accounts a ON a.account_id = ab.account_id
            WHERE ab.year = %s AND a.account_type IN ('Asset','Liability')
            GROUP BY ab.month
            ORDER BY ab.month
        """, (year,))
        return cur.fetchall()


# ------------------------------------------------------------------
# Budgets
# ------------------------------------------------------------------

def set_budget(account_id: int, year: int, monthly_amount: float, month: int | None = None):
    with get_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO budgets (account_id, year, month, monthly_amount)
               VALUES (%s,%s,%s,%s)
               ON DUPLICATE KEY UPDATE monthly_amount = VALUES(monthly_amount)""",
            (account_id, year, month, monthly_amount),
        )


def get_budget_vs_actual(year: int):
    sql = """
        SELECT a.account_id, a.account_name, a.account_type,
               t.month,
               COALESCE(b.budget_amount, 0) AS budget,
               COALESCE(SUM(tx.amount), 0) AS actual
        FROM accounts a
        CROSS JOIN (SELECT 1 month UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
                     UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8
                     UNION SELECT 9 UNION SELECT 10 UNION SELECT 11 UNION SELECT 12) t
        LEFT JOIN v_effective_budget b
               ON b.account_id = a.account_id AND b.year = %s AND b.month = t.month
        LEFT JOIN transactions tx
               ON tx.year = %s AND tx.month = t.month
              AND ((a.account_type = 'Expense' AND tx.dr_account_id = a.account_id)
                OR (a.account_type = 'Income' AND tx.cr_account_id = a.account_id))
        WHERE a.account_type IN ('Income','Expense')
        GROUP BY a.account_id, a.account_name, a.account_type, t.month
        ORDER BY a.account_type, a.account_name, t.month
    """
    with get_cursor() as cur:
        cur.execute(sql, (year, year))
        return cur.fetchall()


# ------------------------------------------------------------------
# Profit & Loss
# ------------------------------------------------------------------

def get_pnl(year: int):
    """Monthly income vs expense for the year, using transactions."""
    sql = """
        SELECT month,
               SUM(CASE WHEN delta='Income' THEN amount ELSE 0 END) AS income,
               SUM(CASE WHEN delta='Expense' THEN amount ELSE 0 END) AS expense
        FROM transactions
        WHERE year = %s AND delta IN ('Income','Expense')
        GROUP BY month ORDER BY month
    """
    with get_cursor() as cur:
        cur.execute(sql, (year,))
        return cur.fetchall()


def get_pnl_by_category(year: int, delta: str):
    sql = """
        SELECT a.account_name,
               SUM(t.amount) AS total
        FROM transactions t
        JOIN accounts a ON a.account_id = (
            CASE WHEN t.delta = 'Income' THEN t.cr_account_id ELSE t.dr_account_id END
        )
        WHERE t.year = %s AND t.delta = %s
        GROUP BY a.account_name
        ORDER BY total DESC
    """
    with get_cursor() as cur:
        cur.execute(sql, (year, delta))
        return cur.fetchall()
