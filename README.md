# Personal Finance – Streamlit dashboard + Tkinter entry app

Two apps sharing one MySQL database:

- **`streamlit_app.py`** – view-only dashboard: account breakdowns, P&L, budget
  vs actual, year-end summary, trends.
- **`tkinter_app.py`** – data entry: one-click recurring payments, manual
  transactions, month-end balances, and managing your recurring payment list.

Both talk to the database through `finance_data.py` (business logic) and
`db.py` (connection), so the two apps always stay in sync.

## 1. Useful commands

```
Set up requirements with:           pip install -r requirements.txt
Enter venv with source:             .venv/bin/activate.fish
Enter Mariadb with:                 mysql -u root -p
Initialise the database with:       mysql -u root -p < schema.sql
Reset password with:                ALTER USER 'finance_app'@'localhost' IDENTIFIED BY 'your_new_password';
                                    ALTER USER 'finance_app'@'127.0.0.1' IDENTIFIED BY 'your_new_password';
                                    FLUSH PRIVILEGES;
```

## 2. Set up the database

```bash
mysql -u root -p < schema.sql
```

This creates the `personal_finance` database and all tables. Then seed your
accounts, e.g.:

```sql
USE personal_finance;
INSERT INTO accounts (account_name, account_type) VALUES
  ('Current Account', 'Asset'),
  ('Savings Account',  'Asset'),
  ('Credit Card',      'Liability'),
  ('Mortgage',         'Liability'),
  ('Salary',           'Income'),
  ('Groceries',        'Expense'),
  ('Rent',             'Expense');
```

If you have existing data in the old wide `Accounts` table, migrate each
month column into a row, e.g. for January:

```sql
INSERT INTO account_balances (account_id, year, month, balance)
SELECT a.account_id, 2025, 1, old.January
FROM old_accounts old
JOIN accounts a ON a.account_name = old.Account;
```
(repeat for each month/year you have).

## 3. Configure credentials

Both apps read connection details from environment variables (see `db.py`).
Easiest: create a `.env` file next to the scripts:

```
FINANCE_DB_HOST=localhost
FINANCE_DB_PORT=3306
FINANCE_DB_USER=root
FINANCE_DB_PASSWORD=your_password
FINANCE_DB_NAME=personal_finance
```

Install `python-dotenv` (included in requirements.txt) so it's picked up
automatically, or just `export` the variables in your shell instead.

## 4. Install & run

```bash
pip install -r requirements.txt

# Data entry app
python tkinter_app.py

# Dashboard
streamlit run streamlit_app.py
```

## 5. Using the Tkinter app day-to-day

- **Manage Recurring** tab: set up each bill/income once (name, Cr/Dr
  accounts, amount, frequency). This is a one-time setup per recurring item.
- **Quick Add** tab: every subsequent month, just click the button for that
  payment, confirm the date/amount in the popup (defaults to today and the
  usual amount), and it's logged. This is the "very easy" recurring-payment
  workflow you asked for.
- **New Transaction** tab: for anything one-off.
- **Bulk Import** tab: for uploading past payments from an Excel (.xlsx/.xls)
  or CSV file. Pick the file, map its columns to Date/Delta/Cr/Dr/Amount
  (Type and Description are optional), click **Preview & Validate**. Bad
  dates, bad amounts, and account names it doesn't recognise are flagged in
  the Status column; if it finds unrecognised account names it will pop up a
  small dialog letting you create them (choose Income/Expense/Asset/Liability)
  or leave them as "Skip" so those rows stay unresolved. Only rows marked
  "OK" get imported when you click **Import valid rows** — nothing is
  written until you confirm.
- **Month-End Balances** tab: once a month, enter the closing balance for
  each Asset/Liability account (bank balances, card balances, mortgage
  balance, etc.) — this feeds the net worth and account breakdown charts.

## 6. Streamlit dashboard pages

- **Overview** – headline KPIs, income vs expense by month, net worth trend.
- **Account Breakdown** – pie + trend line for Assets or Liabilities.
- **Profit & Loss** – monthly P&L waterfall-style chart, income/expense by
  category.
- **Budget vs Actual** – only populated once you add rows to `budgets`.
- **Year End Summary** – net worth and income/expense across *all* years in
  the database, growth and savings-rate year-on-year.
- **Trends & Insights** – savings rate, expense treemap, 3-month rolling
  average spend, biggest single transactions.
- **Transactions** – raw list with CSV export.
