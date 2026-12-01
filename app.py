import os
import sqlite3
from datetime import datetime

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash
)

from intelligence import analyze_complaints

app = Flask(__name__)

secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    if os.environ.get("RENDER"):
        raise RuntimeError("SECRET_KEY environment variable is required in production.")
    secret_key = "temporary-development-key"
app.secret_key = secret_key

DB = os.environ.get("DATABASE_PATH", "grievanceiq.db")


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS complaints(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            department TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            created_at TEXT NOT NULL)""")

        c.execute("""CREATE TABLE IF NOT EXISTS preventive_actions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_ids TEXT NOT NULL,
            department TEXT NOT NULL,
            location TEXT NOT NULL,
            action_title TEXT NOT NULL,
            owner TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TEXT NOT NULL)""")


try:
    init_db()
except Exception:
    pass


@app.route("/")
def dashboard():
    with db() as c:
        rows = [dict(x) for x in c.execute(
            "SELECT * FROM complaints ORDER BY id DESC"
        ).fetchall()]

        actions = [dict(x) for x in c.execute(
            "SELECT * FROM preventive_actions ORDER BY id DESC"
        ).fetchall()]

    report = analyze_complaints(rows)

    total_actions = len(actions)
    completed_actions = sum(x["status"] == "Completed" for x in actions)
    pending_actions = sum(x["status"] == "Pending" for x in actions)

    action_completion_rate = (
        round((completed_actions / total_actions) * 100)
        if total_actions > 0 else 0
    )

    return render_template(
        "dashboard.html",
        complaints=rows,
        report=report,
        actions=actions,
        total=len(rows),
        open_count=sum(x["status"] == "Open" for x in rows),
        resolved_count=sum(x["status"] == "Resolved" for x in rows),
        total_actions=total_actions,
        completed_actions=completed_actions,
        pending_actions=pending_actions,
        action_completion_rate=action_completion_rate
    )


@app.route("/submit", methods=["GET", "POST"])
def submit():
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:100]
        department = request.form.get("department", "").strip()[:100]
        location = request.form.get("location", "").strip()[:100]
        description = request.form.get("description", "").strip()[:2000]

        if not department or not location or not description:
            flash("Please complete all required fields.", "error")
            return redirect(url_for("submit"))

        with db() as c:
            c.execute(
                "INSERT INTO complaints(name,department,location,description,created_at) VALUES(?,?,?,?,?)",
                (name, department, location, description, datetime.now().strftime("%Y-%m-%d %H:%M"))
            )
        flash("Complaint submitted successfully.", "success")
        return redirect(url_for("dashboard"))
    return render_template("submit.html")


@app.post("/status/<int:cid>")
def status(cid):
    value = request.form.get("status", "").strip()
    if value in ("Open", "In Progress", "Resolved"):
        with db() as c:
            c.execute("UPDATE complaints SET status=? WHERE id=?", (value, cid))
    return redirect(url_for("dashboard"))


@app.post("/add-action")
def add_action():
    complaint_ids = request.form.get("complaint_ids", "").strip()[:100]
    department = request.form.get("department", "").strip()[:100]
    location = request.form.get("location", "").strip()[:100]
    action_title = request.form.get("action_title", "").strip()[:250]
    owner = request.form.get("owner", "").strip()[:100]
    due_date = request.form.get("due_date", "").strip()

    if not all([complaint_ids, department, location, action_title, owner, due_date]):
        flash("Please complete all action fields.", "error")
        return redirect(url_for("dashboard"))

    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError:
        flash("Invalid due date format.", "error")
        return redirect(url_for("dashboard"))

    with db() as c:
        c.execute("""
            INSERT INTO preventive_actions
            (complaint_ids, department, location, action_title, owner, due_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            complaint_ids, department, location,
            action_title, owner, due_date,
            datetime.now().strftime("%Y-%m-%d %H:%M")
        ))

    flash("Preventive action saved successfully.", "success")
    return redirect(url_for("dashboard"))


@app.post("/action-status/<int:aid>")
def update_action_status(aid):
    value = request.form.get("status", "").strip()

    if value not in ("Pending", "In Progress", "Completed"):
        flash("Invalid action status.", "error")
        return redirect(url_for("dashboard"))

    with db() as c:
        c.execute(
            "UPDATE preventive_actions SET status=? WHERE id=?",
            (value, aid)
        )

    flash("Preventive action status updated.", "success")
    return redirect(url_for("dashboard"))


@app.route("/demo-data", methods=["GET", "POST"])
def demo_data():
    examples = [
        ("Student 01", "IT / Wi-Fi", "Block A", "Wi-Fi disconnects every few minutes in the evening."),
        ("Student 02", "IT / Wi-Fi", "Block A", "Internet is very slow and keeps disconnecting after 5 PM."),
        ("Student 03", "IT / Wi-Fi", "Block B", "Unable to connect to campus wireless network during peak hours."),
        ("Student 04", "Facilities", "Block C", "The classroom ceiling fans are not working."),
        ("Student 05", "Facilities", "Block C", "Two fans in our classroom have stopped working."),
        ("Student 06", "Water", "Hostel", "There is no drinking water near the hostel common area.")
    ]
    with db() as c:
        if c.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 0:
            for item in examples:
                c.execute(
                    "INSERT INTO complaints(name,department,location,description,created_at) VALUES(?,?,?,?,?)",
                    (*item, datetime.now().strftime("%Y-%m-%d %H:%M"))
                )
    flash("Sample dataset loaded. These are demo records, not real complaints.", "success")
    return redirect(url_for("dashboard"))


@app.route("/clear", methods=["GET", "POST"])
def clear():
    with db() as c:
        c.execute("DELETE FROM complaints")
        c.execute("DELETE FROM preventive_actions")
    flash("All records cleared.", "success")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG", "").lower() == "true")