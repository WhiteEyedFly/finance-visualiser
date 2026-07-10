"""
Personal Finance - Quick Entry (Tkinter)

Three tabs:
  1. Quick Add        - one-click buttons for your recurring/common payments
  2. New Transaction   - full manual entry form
  3. Month-End Balances - enter account balances for a given month/year
  4. Manage Recurring  - add / retire recurring payment templates

Run with:  python tkinter_app.py
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date

import pandas as pd

import finance_data as fd

ACCOUNT_TYPES = ["Income", "Expense", "Asset", "Liability"]
DELTAS = ["Expense", "Income", "Transfer"]
FREQUENCIES = ["Weekly", "Monthly", "Quarterly", "Yearly"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]

def clean_amount(value):
    """Parse amounts that may include currency symbols, commas, or
    accounting-style brackets/dashes for negatives, e.g. '£ 200.00 ',
    '1,536.99', '(21.46)', or even a stray double-dash typo like
    '-£ -159.34'. Any minus sign present means negative (dashes aren't
    parity-counted, since a doubled dash is almost always a typo, not an
    intentional double-negative). Returns a float, or None if unparsable."""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    negative = s.startswith("(") and s.endswith(")")
    if negative:
        s = s[1:-1]
    for symbol in ("£", "$", "€", ","):
        s = s.replace(symbol, "")
    s = s.strip()
    if "-" in s:
        negative = True
        s = s.replace("-", "")
    s = s.strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if negative else v

class FinanceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Personal Finance - Quick Entry")
        self.geometry("780x560")

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.quick_add_tab = QuickAddTab(notebook)
        self.new_txn_tab = NewTransactionTab(notebook)
        self.balances_tab = BalancesTab(notebook)
        self.manage_recurring_tab = ManageRecurringTab(notebook, on_change=self.refresh_quick_add)
        self.bulk_import_tab = BulkImportTab(notebook)

        notebook.add(self.quick_add_tab, text="Quick Add")
        notebook.add(self.new_txn_tab, text="New Transaction")
        notebook.add(self.balances_tab, text="Month-End Balances")
        notebook.add(self.manage_recurring_tab, text="Manage Recurring")
        notebook.add(self.bulk_import_tab, text="Bulk Import")

    def refresh_quick_add(self):
        self.quick_add_tab.refresh()


class QuickAddTab(ttk.Frame):
    """One click per recurring payment. Click -> confirm amount/date -> logged."""

    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Click a recurring payment to log it today",
                  font=("Segoe UI", 12, "bold")).pack(pady=10)
        self.grid_frame = ttk.Frame(self)
        self.grid_frame.pack(fill="both", expand=True, padx=10)
        ttk.Button(self, text="Refresh list", command=self.refresh).pack(pady=6)
        self.refresh()

    def refresh(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        try:
            payments = fd.get_recurring_payments()
        except Exception as e:  # noqa: BLE001
            ttk.Label(self.grid_frame, text=f"DB error: {e}", foreground="red").grid(row=0, column=0)
            return

        if not payments:
            ttk.Label(self.grid_frame, text="No recurring payments yet - add some in 'Manage Recurring'.").grid(row=0, column=0)
            return

        cols = 3
        for i, rp in enumerate(payments):
            r, c = divmod(i, cols)
            label = f"{rp['name']}\n£{rp['amount']:.2f} ({rp['frequency']})"
            btn = ttk.Button(self.grid_frame, text=label, width=22,
                              command=lambda rp=rp: self.quick_log(rp))
            btn.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")

    def quick_log(self, rp):
        QuickLogDialog(self, rp)


class QuickLogDialog(tk.Toplevel):
    """Small popup to confirm date/amount before logging a recurring payment."""

    def __init__(self, parent, rp):
        super().__init__(parent)
        self.rp = rp
        self.title(f"Log: {rp['name']}")
        self.geometry("320x220")
        self.resizable(False, False)

        ttk.Label(self, text=rp["name"], font=("Segoe UI", 11, "bold")).pack(pady=(10, 0))
        ttk.Label(self, text=f"{rp['cr_account']} → {rp['dr_account']}").pack()

        form = ttk.Frame(self)
        form.pack(pady=10, fill="x", padx=16)

        ttk.Label(form, text="Date (YYYY-MM-DD):").grid(row=0, column=0, sticky="w", pady=4)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(form, textvariable=self.date_var).grid(row=0, column=1, pady=4)

        ttk.Label(form, text="Amount:").grid(row=1, column=0, sticky="w", pady=4)
        self.amount_var = tk.StringVar(value=f"{rp['amount']:.2f}")
        ttk.Entry(form, textvariable=self.amount_var).grid(row=1, column=1, pady=4)

        ttk.Button(self, text="Log payment", command=self.submit).pack(pady=10)

    def submit(self):
        try:
            txn_date = date.fromisoformat(self.date_var.get())
            amount = float(self.amount_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Check the date (YYYY-MM-DD) and amount.")
            return
        try:
            fd.apply_recurring_payment(self.rp["recurring_id"], txn_date, amount)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        messagebox.showinfo("Logged", f"{self.rp['name']} logged for {txn_date}.")
        self.destroy()


class NewTransactionTab(ttk.Frame):
    """Full manual entry, for one-off / non-recurring transactions."""

    def __init__(self, parent):
        super().__init__(parent)
        form = ttk.Frame(self)
        form.pack(padx=20, pady=20, anchor="w")

        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.delta_var = tk.StringVar(value="Expense")
        self.cr_var = tk.StringVar()
        self.dr_var = tk.StringVar()
        self.type_var = tk.StringVar()
        self.desc_var = tk.StringVar()
        self.amount_var = tk.StringVar()

        r = 0
        ttk.Label(form, text="Date (YYYY-MM-DD)").grid(row=r, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.date_var, width=30).grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Delta").grid(row=r, column=0, sticky="w", pady=4)
        ttk.Combobox(form, textvariable=self.delta_var, values=DELTAS, state="readonly", width=27).grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Cr Account (money from)").grid(row=r, column=0, sticky="w", pady=4)
        self.cr_combo = ttk.Combobox(form, textvariable=self.cr_var, state="readonly", width=27)
        self.cr_combo.grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Dr Account (money to)").grid(row=r, column=0, sticky="w", pady=4)
        self.dr_combo = ttk.Combobox(form, textvariable=self.dr_var, state="readonly", width=27)
        self.dr_combo.grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Type").grid(row=r, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.type_var, width=30).grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Description").grid(row=r, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.desc_var, width=30).grid(row=r, column=1, pady=4); r += 1

        ttk.Label(form, text="Amount").grid(row=r, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.amount_var, width=30).grid(row=r, column=1, pady=4); r += 1

        ttk.Button(form, text="Refresh account lists", command=self.load_accounts).grid(row=r, column=0, pady=10)
        ttk.Button(form, text="Save transaction", command=self.submit).grid(row=r, column=1, pady=10)

        self._account_map = {}
        self.load_accounts()

    def load_accounts(self):
        try:
            accounts = fd.get_accounts()
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        self._account_map = {f"{a['account_name']} ({a['account_type']})": a["account_id"] for a in accounts}
        names = list(self._account_map.keys())
        self.cr_combo["values"] = names
        self.dr_combo["values"] = names

    def submit(self):
        try:
            txn_date = date.fromisoformat(self.date_var.get())
            amount = float(self.amount_var.get())
            cr_id = self._account_map[self.cr_var.get()]
            dr_id = self._account_map[self.dr_var.get()]
        except (ValueError, KeyError):
            messagebox.showerror("Invalid input", "Check date, amount, and that both accounts are selected.")
            return
        try:
            fd.add_transaction(txn_date, self.delta_var.get(), cr_id, dr_id, amount,
                                self.type_var.get(), self.desc_var.get())
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        messagebox.showinfo("Saved", "Transaction saved.")
        self.amount_var.set("")
        self.desc_var.set("")


class BalancesTab(ttk.Frame):
    """Enter month-end balances for Asset/Liability accounts."""

    def __init__(self, parent):
        super().__init__(parent)
        top = ttk.Frame(self)
        top.pack(padx=20, pady=10, anchor="w")

        ttk.Label(top, text="Year").grid(row=0, column=0, sticky="w")
        self.year_var = tk.StringVar(value=str(date.today().year))
        ttk.Entry(top, textvariable=self.year_var, width=8).grid(row=0, column=1, padx=6)

        ttk.Label(top, text="Month").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.month_var = tk.StringVar(value=MONTH_NAMES[date.today().month - 1])
        ttk.Combobox(top, textvariable=self.month_var, values=MONTH_NAMES, state="readonly", width=12).grid(row=0, column=3, padx=6)

        ttk.Button(top, text="Load accounts", command=self.build_rows).grid(row=0, column=4, padx=12)

        self.rows_frame = ttk.Frame(self)
        self.rows_frame.pack(fill="both", expand=True, padx=20, pady=10)
        self.entries = {}

        ttk.Button(self, text="Save all balances", command=self.save_all).pack(pady=10)
        self.build_rows()

    def build_rows(self):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        self.entries = {}
        try:
            accounts = [a for a in fd.get_accounts() if a["account_type"] in ("Asset", "Liability")]
        except Exception as e:  # noqa: BLE001
            ttk.Label(self.rows_frame, text=f"DB error: {e}", foreground="red").grid(row=0, column=0)
            return

        ttk.Label(self.rows_frame, text="Account", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(self.rows_frame, text="Balance", font=("Segoe UI", 10, "bold")).grid(row=0, column=1, sticky="w")
        for i, a in enumerate(accounts, start=1):
            ttk.Label(self.rows_frame, text=f"{a['account_name']} ({a['account_type']})").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar()
            ttk.Entry(self.rows_frame, textvariable=var, width=15).grid(row=i, column=1, pady=2)
            self.entries[a["account_id"]] = var

    def save_all(self):
        try:
            year = int(self.year_var.get())
            month = MONTH_NAMES.index(self.month_var.get()) + 1
        except ValueError:
            messagebox.showerror("Invalid input", "Check year/month.")
            return
        saved = 0
        for account_id, var in self.entries.items():
            val = var.get().strip()
            if val == "":
                continue
            try:
                balance = float(val)
                fd.upsert_account_balance(account_id, year, month, balance)
                saved += 1
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("Database error", f"Account {account_id}: {e}")
                return
        messagebox.showinfo("Saved", f"Saved {saved} balance(s) for {self.month_var.get()} {year}.")


class ManageRecurringTab(ttk.Frame):
    """Add new recurring payment templates, or retire old ones."""

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.on_change = on_change

        form = ttk.LabelFrame(self, text="Add recurring payment")
        form.pack(padx=20, pady=10, fill="x")

        self.name_var = tk.StringVar()
        self.delta_var = tk.StringVar(value="Expense")
        self.cr_var = tk.StringVar()
        self.dr_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.freq_var = tk.StringVar(value="Monthly")
        self.day_var = tk.StringVar()
        self.type_var = tk.StringVar()
        self.desc_var = tk.StringVar()

        r = 0
        ttk.Label(form, text="Name").grid(row=r, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.name_var, width=25).grid(row=r, column=1, pady=4)
        ttk.Label(form, text="Delta").grid(row=r, column=2, sticky="w", padx=6)
        ttk.Combobox(form, textvariable=self.delta_var, values=DELTAS, state="readonly", width=15).grid(row=r, column=3, pady=4); r += 1

        ttk.Label(form, text="Cr Account").grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self.cr_combo = ttk.Combobox(form, textvariable=self.cr_var, state="readonly", width=25)
        self.cr_combo.grid(row=r, column=1, pady=4)
        ttk.Label(form, text="Dr Account").grid(row=r, column=2, sticky="w", padx=6)
        self.dr_combo = ttk.Combobox(form, textvariable=self.dr_var, state="readonly", width=25)
        self.dr_combo.grid(row=r, column=3, pady=4); r += 1

        ttk.Label(form, text="Amount").grid(row=r, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.amount_var, width=25).grid(row=r, column=1, pady=4)
        ttk.Label(form, text="Frequency").grid(row=r, column=2, sticky="w", padx=6)
        ttk.Combobox(form, textvariable=self.freq_var, values=FREQUENCIES, state="readonly", width=15).grid(row=r, column=3, pady=4); r += 1

        ttk.Label(form, text="Typical day of month").grid(row=r, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.day_var, width=25).grid(row=r, column=1, pady=4)
        ttk.Label(form, text="Type").grid(row=r, column=2, sticky="w", padx=6)
        ttk.Entry(form, textvariable=self.type_var, width=15).grid(row=r, column=3, pady=4); r += 1

        ttk.Label(form, text="Description").grid(row=r, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.desc_var, width=25).grid(row=r, column=1, pady=4)
        ttk.Button(form, text="Add", command=self.add_recurring).grid(row=r, column=3, pady=4)
        r += 1

        list_frame = ttk.LabelFrame(self, text="Existing recurring payments")
        list_frame.pack(padx=20, pady=10, fill="both", expand=True)
        self.tree = ttk.Treeview(list_frame, columns=("name", "amount", "freq", "cr", "dr"), show="headings")
        for col, label, w in [("name", "Name", 140), ("amount", "Amount", 80),
                               ("freq", "Frequency", 90), ("cr", "Cr", 140), ("dr", "Dr", 140)]:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=w)
        self.tree.pack(fill="both", expand=True, side="left")
        ttk.Button(list_frame, text="Retire selected", command=self.retire_selected).pack(side="left", padx=8, anchor="n")

        self.load_accounts()
        self.refresh_list()

    def load_accounts(self):
        try:
            accounts = fd.get_accounts()
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        self._account_map = {f"{a['account_name']} ({a['account_type']})": a["account_id"] for a in accounts}
        names = list(self._account_map.keys())
        self.cr_combo["values"] = names
        self.dr_combo["values"] = names

    def refresh_list(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        try:
            for rp in fd.get_recurring_payments():
                self.tree.insert("", "end", iid=rp["recurring_id"],
                                  values=(rp["name"], f"{rp['amount']:.2f}", rp["frequency"],
                                          rp["cr_account"], rp["dr_account"]))
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))

    def add_recurring(self):
        try:
            cr_id = self._account_map[self.cr_var.get()]
            dr_id = self._account_map[self.dr_var.get()]
            amount = float(self.amount_var.get())
            day = int(self.day_var.get()) if self.day_var.get().strip() else None
        except (ValueError, KeyError):
            messagebox.showerror("Invalid input", "Check accounts, amount, and day of month.")
            return
        if not self.name_var.get().strip():
            messagebox.showerror("Invalid input", "Name is required.")
            return
        try:
            fd.add_recurring_payment(self.name_var.get(), self.delta_var.get(), cr_id, dr_id,
                                      amount, self.freq_var.get(), day,
                                      self.type_var.get(), self.desc_var.get())
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        self.name_var.set(""); self.amount_var.set(""); self.day_var.set("")
        self.type_var.set(""); self.desc_var.set("")
        self.refresh_list()
        if self.on_change:
            self.on_change()

    def retire_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        recurring_id = int(sel[0])
        try:
            fd.deactivate_recurring_payment(recurring_id)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        self.refresh_list()
        if self.on_change:
            self.on_change()


class BulkImportTab(ttk.Frame):
    """Import past payments in bulk from an Excel (.xlsx/.xls) or CSV file.

    Workflow: pick a file -> map its columns to our fields -> preview &
    validate (flags bad dates/amounts and account names it doesn't
    recognise) -> resolve unknown accounts -> import.
    """

    REQUIRED_FIELDS = ["Date", "Delta", "Cr", "Dr", "Amount"]
    OPTIONAL_FIELDS = ["Type", "Description"]
    GUESS_MAP = {
        "Date": ["date"], "Delta": ["delta"], "Cr": ["cr", "credit"],
        "Dr": ["dr", "debit"], "Amount": ["amount"],
        "Type": ["type"], "Description": ["description", "desc"],
    }

    def __init__(self, parent):
        super().__init__(parent)
        self.df = None
        self.mapping_vars = {}
        self.parsed_rows = []

        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)
        ttk.Button(top, text="Browse Excel/CSV file...", command=self.browse_file).pack(side="left")
        self.file_label = ttk.Label(top, text="No file selected")
        self.file_label.pack(side="left", padx=10)

        self.mapping_frame = ttk.LabelFrame(self, text="Map your file's columns to these fields (* required)")
        self.mapping_frame.pack(fill="x", padx=10, pady=(0, 10))

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=10)
        ttk.Button(btn_frame, text="Preview & Validate", command=self.preview).pack(side="left")
        self.import_btn = ttk.Button(btn_frame, text="Import valid rows", command=self.do_import, state="disabled")
        self.import_btn.pack(side="left", padx=8)

        self.summary_label = ttk.Label(self, text="")
        self.summary_label.pack(anchor="w", padx=10, pady=(6, 0))

        preview_frame = ttk.LabelFrame(self, text="Preview")
        preview_frame.pack(fill="both", expand=True, padx=10, pady=10)
        cols = [("date", "Date", 85), ("delta", "Delta", 75), ("cr", "Cr", 130), ("dr", "Dr", 130),
                ("type", "Type", 90), ("desc", "Description", 160), ("amount", "Amount", 75),
                ("status", "Status", 200)]
        self.tree = ttk.Treeview(preview_frame, columns=[c[0] for c in cols], show="headings")
        for key, label, w in cols:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=w)
        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="left", fill="y")

    def browse_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Excel/CSV files", "*.xlsx *.xls *.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            self.df = pd.read_csv(path) if path.lower().endswith(".csv") else pd.read_excel(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Error reading file", str(e))
            return
        self.file_label.config(text=path.split("/")[-1].split("\\")[-1])
        self.import_btn.config(state="disabled")
        self.build_mapping_ui()

    def build_mapping_ui(self):
        for w in self.mapping_frame.winfo_children():
            w.destroy()
        self.mapping_vars = {}
        columns = list(self.df.columns)
        for i, field in enumerate(self.REQUIRED_FIELDS + self.OPTIONAL_FIELDS):
            label = f"{field}{'*' if field in self.REQUIRED_FIELDS else ''}"
            ttk.Label(self.mapping_frame, text=label).grid(row=i, column=0, sticky="w", padx=6, pady=3)
            var = tk.StringVar(value="(none)")
            for col in columns:
                if str(col).strip().lower() in self.GUESS_MAP.get(field, []):
                    var.set(col)
                    break
            ttk.Combobox(self.mapping_frame, textvariable=var, values=["(none)"] + columns,
                         state="readonly", width=30).grid(row=i, column=1, pady=3, padx=6)
            self.mapping_vars[field] = var

    def preview(self):
        if self.df is None:
            messagebox.showinfo("No file", "Pick a file first.")
            return
        mapping = {f: (v.get() if v.get() != "(none)" else None) for f, v in self.mapping_vars.items()}
        missing = [f for f in self.REQUIRED_FIELDS if not mapping[f]]
        if missing:
            messagebox.showerror("Missing mapping", f"Please map: {', '.join(missing)}")
            return

        account_map = fd.get_account_name_map()
        unknown_names = set()
        parsed = []
        for idx, row in self.df.iterrows():
            try:
                txn_date = pd.to_datetime(row[mapping["Date"]], dayfirst=True, errors="coerce")
                delta_raw = str(row[mapping["Delta"]]).strip().title()
                cr_name = str(row[mapping["Cr"]]).strip()
                dr_name = str(row[mapping["Dr"]]).strip()
                amount = clean_amount(row[mapping["Amount"]])
                type_ = str(row[mapping["Type"]]).strip() if mapping.get("Type") else ""
                desc = str(row[mapping["Description"]]).strip() if mapping.get("Description") else ""
            except Exception as e:  # noqa: BLE001
                parsed.append({"parse_error": str(e)})
                continue

            if cr_name.lower() not in account_map:
                unknown_names.add(cr_name)
            if dr_name.lower() not in account_map:
                unknown_names.add(dr_name)

            parsed.append({
                "txn_date": txn_date, "delta": delta_raw, "cr_name": cr_name, "dr_name": dr_name,
                "type": type_, "description": desc, "amount": amount,
            })

        if unknown_names:
            dlg = AccountResolutionDialog(self, sorted(n for n in unknown_names if n and n.lower() != "nan"))
            self.wait_window(dlg)
            account_map = fd.get_account_name_map()

        self.parsed_rows = []
        for w in self.tree.get_children():
            self.tree.delete(w)
        skipped = 0

        for r in parsed:
            if "parse_error" in r:
                self.tree.insert("", "end", values=("?", "?", "?", "?", "?", "?", "?", f"error: {r['parse_error']}"))
                skipped += 1
                continue

            issues = []
            if pd.isna(r["txn_date"]):
                issues.append("bad date")
            if r["delta"] not in DELTAS:
                issues.append(f"unknown delta '{r['delta']}'")
            if pd.isna(r["amount"]):
                issues.append("bad amount")
            cr_id = account_map.get(r["cr_name"].lower())
            dr_id = account_map.get(r["dr_name"].lower())
            if cr_id is None:
                issues.append(f"unresolved Cr '{r['cr_name']}'")
            if dr_id is None:
                issues.append(f"unresolved Dr '{r['dr_name']}'")

            display_date = r["txn_date"].date().isoformat() if not pd.isna(r["txn_date"]) else "?"
            ok = not issues
            self.tree.insert("", "end", values=(
                display_date, r["delta"], r["cr_name"], r["dr_name"], r["type"], r["description"],
                r["amount"], "OK" if ok else "; ".join(issues),
            ))
            if ok:
                self.parsed_rows.append({
                    "txn_date": r["txn_date"].date(), "delta": r["delta"],
                    "cr_account_id": cr_id, "dr_account_id": dr_id,
                    "type": r["type"], "description": r["description"], "amount": float(r["amount"]),
                })
            else:
                skipped += 1

        self.summary_label.config(text=f"{len(self.parsed_rows)} row(s) ready to import, {skipped} skipped (see Status column).")
        self.import_btn.config(state="normal" if self.parsed_rows else "disabled")

    def do_import(self):
        if not self.parsed_rows:
            return
        if not messagebox.askyesno("Confirm import", f"Import {len(self.parsed_rows)} transaction(s)?"):
            return
        try:
            count = fd.bulk_insert_transactions(self.parsed_rows)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Database error", str(e))
            return
        messagebox.showinfo("Import complete", f"Imported {count} transaction(s).")
        self.import_btn.config(state="disabled")
        self.parsed_rows = []


class AccountResolutionDialog(tk.Toplevel):
    """Lets the user create accounts for names found in the import file
    that don't exist yet, or skip rows that reference them."""

    def __init__(self, parent, unknown_names):
        super().__init__(parent)
        self.title("Unrecognised accounts found")
        self.resizable(False, False)

        ttk.Label(
            self,
            text="These account names in your file don't exist yet.\n"
                 "Pick a type to create them now, or leave as 'Skip' to\n"
                 "leave the related transaction rows unresolved.",
            justify="left",
        ).pack(padx=12, pady=(12, 8), anchor="w")

        form = ttk.Frame(self)
        form.pack(padx=12, fill="both", expand=True)
        self.choices = {}
        for i, name in enumerate(unknown_names):
            ttk.Label(form, text=name, width=28).grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value="Skip")
            ttk.Combobox(form, textvariable=var, values=["Skip"] + ACCOUNT_TYPES,
                         state="readonly", width=15).grid(row=i, column=1, pady=2)
            self.choices[name] = var

        ttk.Button(self, text="Create selected & continue", command=self.submit).pack(pady=12)
        self.grab_set()

    def submit(self):
        for name, var in self.choices.items():
            choice = var.get()
            if choice != "Skip":
                try:
                    fd.add_account(name, choice)
                except Exception as e:  # noqa: BLE001
                    messagebox.showerror("Database error", f"{name}: {e}")
        self.destroy()


if __name__ == "__main__":
    app = FinanceApp()
    app.mainloop()
