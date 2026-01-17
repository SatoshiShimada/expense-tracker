import csv
import io

from flask import Flask, render_template, request, redirect, send_file

import sqlite3

app = Flask(__name__)
DB_NAME = "kakeibo.db"

def get_db():
    return sqlite3.connect(DB_NAME)

def migrate_v1_to_v2(c):
    existing_columns = [
        row[1] for row in c.execute("PRAGMA table_info(expenses)")
    ]
    if "summary" not in existing_columns:
        c.execute("ALTER TABLE expenses ADD COLUMN summary TEXT")
    if "payment_method" not in existing_columns:
        c.execute("ALTER TABLE expenses ADD COLUMN payment_method TEXT")
    return

def migrate_v2_to_v3(c):
    c.execute("ALTER TABLE expenses ADD COLUMN payer_id INTEGER DEFAULT 1")
    c.execute("ALTER TABLE expenses ADD COLUMN my_share INTEGER")
    c.execute("ALTER TABLE expenses ADD COLUMN partner_share INTEGER")

    c.execute("UPDATE expenses SET my_share = amount, partner_share = 0")
    return

def init_db():
    conn = get_db()
    c = conn.cursor()

    # schema version
    c.execute("""
        CREATE TABLE IF NOT EXISTS schema_version(
        version INTEGER NOT NULL
        )
    """)
    # initial version
    row = c.execute("SELECT version FROM schema_version").fetchone()
    if row is None:
        c.execute("INSERT INTO schema_version VALUES (3)")
        version = 3
    else:
        version = row[0]

    # expenses table
    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount INTEGER NOT NULL,
            category TEXT NOT NULL,
            memo TEXT,
            summary TEXT,
            payment_method TEXT,
            payer_id INTEGER NOT NULL,
            my_share INTEGER NOT NULL,
            partner_share INTEGER NOT NULL
        )
    """)

    # migration
    if version < 2:
        migrate_v1_to_v2(c)
        c.execute("UPDATE schema_version SET version = 2")

    if version < 3:
        migrate_v2_to_v3(c)
        c.execute("UPDATE schema_version SET version = 3")

    c.execute("""
        CREATE TABLE IF NOT EXISTS presets(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            amount INTEGER,
            memo TEXT,
            summary TEXT,
            payment_method TEXT
        )
    """)

    # migration
    existing_columns = [
        row[1] for row in c.execute("PRAGMA table_info(presets)")
    ]
    if "summary" not in existing_columns:
        c.execute("ALTER TABLE presets ADD COLUMN summary TEXT")
    if "payment_method" not in existing_columns:
        c.execute("ALTER TABLE presets ADD COLUMN payment_method TEXT")

    c.execute("""
        CREATE TABLE IF NOT EXISTS categories(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    c.executemany(
        "INSERT OR IGNORE INTO categories (name) VALUES (?)",
        [
            ("食費",),
            ("移動費",),
            ("遊興費",),
            ("日用品",),
            ("生活必需品",),
            ("車",),
            ("薬代",),
            ("雑費",),
            ("給与",),
            ("雑収入",),
            ("水道光熱費",),
            ("家賃",),
        ]
    )

    c.execute("""
        CREATE TABLE IF NOT EXISTS payment_methods(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    c.executemany(
        "INSERT OR IGNORE INTO payment_methods (name) VALUES (?)",
        [
            ("現金",),
            ("amex",),
            ("Mobile PASMO",),
            ("つけ",),
            ("jcb",),
            ("口座",),
            ("waon",),
            ("イオンカード",),
            ("View card gold",),
            ("Suica",),
        ]
    )

    c.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        )
    """)

    c.execute("INSERT OR IGNORE INTO users VALUES (1, '自分'), (2, '相手')")

    conn.commit()
    conn.close()

@app.route("/", methods=["GET", "POST"])
def index():
    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        date = request.form["date"]
        amount = request.form["amount"]
        category = request.form["category"]
        memo = request.form["memo"]
        summary = request.form["summary"]
        payment_method = request.form["payment_method"]
        payer_id = int(request.form["payer_id"])
        my_share = int(request.form["my_share"])
        partner_share = int(request.form["partner_share"])

        c.execute(
            "INSERT INTO expenses (date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share))
        conn.commit()
        return redirect("/")

    c.execute("SELECT id, date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share FROM expenses ORDER BY date DESC")
    expenses = c.fetchall()

    c.execute("SELECT SUM(amount) FROM expenses WHERE amount < 0")
    total = c.fetchone()[0] or 0

    c.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        WHERE amount < 0
        GROUP BY category
    """)
    category_totals = c.fetchall()

    c.execute("""
        SELECT strftime('%Y-%m', date) AS month, SUM(amount)
        FROM expenses
        WHERE amount < 0
        GROUP BY month
        ORDER BY month
    """)
    monthly_totals = c.fetchall()

    c.execute("SELECT id, name, category, amount, memo, summary, payment_method FROM presets")
    presets = c.fetchall()

    c.execute("SELECT name FROM categories ORDER BY name")
    categories = [ row[0] for row in c.fetchall() ]

    c.execute("SELECT name FROM payment_methods ORDER BY name")
    payment_methods = [ row[0] for row in c.fetchall() ]

    conn.close()
    return render_template("index.html",
        expenses=expenses,
        total=total,
        category_totals=category_totals,
        monthly_totals=monthly_totals,
        presets=presets,
        categories=categories,
        payment_methods=payment_methods
    )

@app.route("/export")
def export_csv():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share FROM expenses")
    rows = c.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "amount", "category", "memo", "summary", "payment_method", "payer_id", "my_share", "partner_share"])
    writer.writerows(rows)
    
    output.seek(0)

    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="kakeibo.csv"
    )

@app.route("/import", methods=["POST"])
def import_csv():
    file = request.files["file"]
    if not file:
        return redirect("/")

    stream = io.StringIO(file.stream.read().decode("utf-8"))
    reader = csv.DictReader(stream)

    conn = get_db()
    c = conn.cursor()

    for row in reader:
        c.execute(
            "INSERT INTO expenses (date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["date"],
                int(row["amount"]),
                row["category"],
                row.get("memo", ""),
                row.get("summary"),
                row.get("payment_method"),
                int(row.get("payer_id")),
                row.get("my_share"),
                row.get("partner_share"),
            )
        )

    conn.commit()
    conn.close()

    return redirect("/")

@app.route("/add_preset", methods=["POST"])
def add_preset():
    conn = get_db()
    c = conn.cursor()
    c.execute(
            "INSERT INTO presets (name, category, amount, memo, summary, payment_method) VALUES (?, ?, ?, ?, ?, ?)",
            (
                request.form["name"],
                request.form["category"],
                request.form["amount"] or None,
                request.form["memo"],
                request.form["summary"],
                request.form["payment_method"],
            )
    )
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/add_category", methods=["POST"])
def add_category():
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO categories (name) VALUES (?)", (request.form["name"],))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    conn.close()
    return redirect("/")

@app.route("/add_payment_method", methods=["POST"])
def add_payment_method():
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO payment_methods (name) VALUES (?)", (request.form["name"],))
        conn.commit()
    except sqlite3.IngegrityError:
        pass
    conn.close()
    return redirect("/")

@app.route("/edit/<int:expense_id>")
def edit(expense_id):
    conn = get_db()
    c = conn.cursor()

    c.execute(
        "SELECT id, date, amount, category, memo, summary, payment_method, payer_id, my_share, partner_share FROM expenses WHERE id = ?",
        (expense_id,)
    )
    expense = c.fetchone()

    c.execute("SELECT name FROM categories ORDER BY name")
    categories = [ row[0] for row in c.fetchall() ]

    c.execute("SELECT name FROM payment_methods ORDER BY name")
    payment_methods = [ row[0] for row in c.fetchall() ]

    conn.close()
    return render_template(
        "edit.html",
        expense=expense,
        categories=categories,
        payment_methods=payment_methods
    )

@app.route("/update/<int:expense_id>", methods=["POST"])
def update(expense_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        UPDATE expenses
        SET date = ?, amount = ?, category = ?, memo = ?, summary = ?, payment_method = ?, payer_id = ?, my_share = ?, partner_share = ?
        WHERE id = ?
    """, (
        request.form["date"],
        request.form["amount"],
        request.form["category"],
        request.form["memo"],
        request.form["summary"],
        request.form["payment_method"],
        request.form["payer_id"],
        request.form["my_share"],
        request.form["partner_share"],
        expense_id
    ))

    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/delete/<int:expense_id>", methods=["POST"])
def delete(expense_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()
    return redirect("/")

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)

