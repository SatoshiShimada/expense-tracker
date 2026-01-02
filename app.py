from flask import Flask, render_template, request, redirect

import sqlite3

app = Flask(__name__)
DB_NAME = "kakeibo.db"

def get_db():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        amount INTEGER NOT NULL,
        category TEXT NOT NULL,
        memo TEXT
    )
    """)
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

        c.execute(
            "INSERT INTO expenses (date, amount, category, memo) VALUES (?, ?, ?, ?)",
            (date, amount, category, memo))
        conn.commit()
        return redirect("/")

    c.execute("SELECT date, amount, category, memo FROM expenses ORDER BY date DESC")
    expenses = c.fetchall()

    c.execute("SELECT SUM(amount) FROM expenses")
    total = c.fetchone()[0] or 0

    c.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        GROUP BY category
    """)
    category_totals = c.fetchall()

    c.execute("""
        SELECT strftime('%Y-%m', date) AS month, SUM(amount)
        FROM expenses
        GROUP BY month
        ORDER BY month
    """)
    monthly_totals = c.fetchall()

    conn.close()
    return render_template("index.html",
        expenses=expenses,
        total=total,
        category_totals=category_totals,
        monthly_totals=monthly_totals
    )

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)

