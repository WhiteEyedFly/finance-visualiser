-- ============================================================
-- Personal Finance Database Schema
-- Generalised to work over any number of years.
-- ============================================================

CREATE DATABASE IF NOT EXISTS personal_finance
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE personal_finance;

-- ------------------------------------------------------------
-- 1. ACCOUNTS
--    One row per account (e.g. "Current Account", "Groceries",
--    "Salary", "Credit Card", "Mortgage"). Acc. Type drives how
--    the account behaves in reports (P&L vs Balance Sheet).
-- ------------------------------------------------------------
CREATE TABLE accounts (
    account_id     INT AUTO_INCREMENT PRIMARY KEY,
    account_name   VARCHAR(100) NOT NULL UNIQUE,
    account_type   ENUM('Income', 'Expense', 'Asset', 'Liability') NOT NULL,
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------
-- 2. ACCOUNT_BALANCES
--    Replaces the old "Jan...Dec" columns. One row per
--    account/year/month = fully generalised across any number
--    of years. Only really meaningful for Asset/Liability
--    accounts (month-end balances), but works for any account.
-- ------------------------------------------------------------
CREATE TABLE account_balances (
    balance_id     INT AUTO_INCREMENT PRIMARY KEY,
    account_id     INT NOT NULL,
    year           SMALLINT NOT NULL,
    month          TINYINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    balance        DECIMAL(14,2) NOT NULL,
    UNIQUE KEY uq_account_year_month (account_id, year, month),
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------
-- 3. TRANSACTIONS  (was "Input")
--    "Month" is no longer stored directly - it's derived from
--    Date, which already carries the year, so this table was
--    already year-generic; we just tidy it up and turn Cr/Dr
--    into real foreign keys to accounts.
-- ------------------------------------------------------------
CREATE TABLE transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    txn_date       DATE NOT NULL,
    delta          ENUM('Expense', 'Income', 'Transfer') NOT NULL,
    cr_account_id  INT NOT NULL,        -- account credited (money leaves)
    dr_account_id  INT NOT NULL,        -- account debited (money lands)
    type           VARCHAR(100),        -- free-text category / sub-type
    description    VARCHAR(255),
    amount         DECIMAL(14,2) NOT NULL,
    year           SMALLINT GENERATED ALWAYS AS (YEAR(txn_date)) STORED,
    month          TINYINT   GENERATED ALWAYS AS (MONTH(txn_date)) STORED,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cr_account_id) REFERENCES accounts(account_id),
    FOREIGN KEY (dr_account_id) REFERENCES accounts(account_id),
    INDEX idx_txn_date (txn_date),
    INDEX idx_year_month (year, month)
);

-- ------------------------------------------------------------
-- 4. RECURRING_PAYMENTS
--    Templates for common/recurring payments so the Tkinter
--    app can offer "one click" entry.
-- ------------------------------------------------------------
CREATE TABLE recurring_payments (
    recurring_id   INT AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,       -- e.g. "Rent", "Netflix"
    delta          ENUM('Expense', 'Income', 'Transfer') NOT NULL,
    cr_account_id  INT NOT NULL,
    dr_account_id  INT NOT NULL,
    type           VARCHAR(100),
    description    VARCHAR(255),
    amount         DECIMAL(14,2) NOT NULL,      -- default amount, editable at entry time
    frequency      ENUM('Weekly','Monthly','Quarterly','Yearly') NOT NULL DEFAULT 'Monthly',
    day_of_month   TINYINT,                     -- typical due day, informational
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order     INT NOT NULL DEFAULT 0,       -- lets you order the quick-add buttons
    FOREIGN KEY (cr_account_id) REFERENCES accounts(account_id),
    FOREIGN KEY (dr_account_id) REFERENCES accounts(account_id)
);

-- ------------------------------------------------------------
-- 5. BUDGETS
--    A monthly budget figure per Income/Expense account per
--    year. NULL month = applies to every month of that year.
-- ------------------------------------------------------------
CREATE TABLE budgets (
    budget_id      INT AUTO_INCREMENT PRIMARY KEY,
    account_id     INT NOT NULL,
    year           SMALLINT NOT NULL,
    month          TINYINT NULL CHECK (month BETWEEN 1 AND 12),
    monthly_amount DECIMAL(14,2) NOT NULL,
    UNIQUE KEY uq_budget (account_id, year, month),
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------
-- Handy view: effective budget per account/year/month, falling
-- back to the year-level (month IS NULL) budget if no specific
-- monthly figure was set.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_effective_budget AS
SELECT
    a.account_id,
    a.account_name,
    a.account_type,
    y.year,
    m.month,
    COALESCE(bm.monthly_amount, by_yr.monthly_amount) AS budget_amount
FROM accounts a
CROSS JOIN (SELECT DISTINCT year FROM (
        SELECT year FROM transactions
        UNION SELECT year FROM account_balances
        UNION SELECT year FROM budgets
    ) t) y
CROSS JOIN (SELECT 1 AS month UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
            UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8
            UNION SELECT 9 UNION SELECT 10 UNION SELECT 11 UNION SELECT 12) m
LEFT JOIN budgets bm ON bm.account_id = a.account_id AND bm.year = y.year AND bm.month = m.month
LEFT JOIN budgets by_yr ON by_yr.account_id = a.account_id AND by_yr.year = y.year AND by_yr.month IS NULL
WHERE a.account_type IN ('Income','Expense');
