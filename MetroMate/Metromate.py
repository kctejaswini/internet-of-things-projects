from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path
from datetime import datetime
import qrcode
import io
import base64

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB_PATH = Path(__file__).with_name("metromate.db")
QR_DIR = Path(__file__).with_name("static") / "qr"
QR_DIR.mkdir(parents=True, exist_ok=True)

# Demo station data. Replace with official station names and fares for your metro network.
STATIONS = [
    "Majestic", "MG Road", "Indiranagar", "Baiyappanahalli",
    "Yeshwanthpur", "Jayanagar", "RV Road", "Silk Institute"
]

def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                passenger TEXT NOT NULL,
                source TEXT NOT NULL,
                destination TEXT NOT NULL,
                journey_date TEXT NOT NULL,
                fare REAL NOT NULL,
                qr_file TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

def calculate_fare(source, destination):
    # Sample fare logic for demonstration only.
    distance = abs(STATIONS.index(source) - STATIONS.index(destination))
    return round(10 + distance * 5, 2)

def create_qr(ticket_id, passenger, source, destination, journey_date):
    content = (
        f"MetroMate Demo Ticket\\nTicket: {ticket_id}\\nPassenger: {passenger}\\n"
        f"From: {source}\\nTo: {destination}\\nDate: {journey_date}"
    )
    image = qrcode.make(content)
    filename = f"ticket_{ticket_id}.png"
    image.save(QR_DIR / filename)
    return filename

@app.route("/")
def home():
    with get_db() as db:
        total = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        latest = db.execute(
            "SELECT * FROM tickets ORDER BY id DESC LIMIT 5"
        ).fetchall()
    return render_template("home.html", stations=STATIONS, total=total, latest=latest)

@app.route("/book", methods=["POST"])
def book_ticket():
    passenger = request.form.get("passenger", "").strip()
    source = request.form.get("source", "")
    destination = request.form.get("destination", "")
    journey_date = request.form.get("journey_date", "")

    if not passenger or source not in STATIONS or destination not in STATIONS:
        flash("Please enter passenger details and select valid stations.", "error")
        return redirect(url_for("home"))
    if source == destination:
        flash("Starting station and destination must be different.", "error")
        return redirect(url_for("home"))
    try:
        datetime.strptime(journey_date, "%Y-%m-%d")
    except ValueError:
        flash("Please select a valid journey date.", "error")
        return redirect(url_for("home"))

    fare = calculate_fare(source, destination)
    with get_db() as db:
        cursor = db.execute(
            """INSERT INTO tickets
               (passenger, source, destination, journey_date, fare, qr_file, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (passenger, source, destination, journey_date, fare, "pending",
             datetime.now().isoformat(timespec="seconds"))
        )
        ticket_id = cursor.lastrowid
        qr_file = create_qr(ticket_id, passenger, source, destination, journey_date)
        db.execute("UPDATE tickets SET qr_file=? WHERE id=?", (qr_file, ticket_id))

    flash(f"Ticket #{ticket_id} booked successfully. Demo fare: ₹{fare:.2f}", "success")
    return redirect(url_for("ticket", ticket_id=ticket_id))

@app.route("/ticket/<int:ticket_id>")
def ticket(ticket_id):
    with get_db() as db:
        item = db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if item is None:
        flash("Ticket not found.", "error")
        return redirect(url_for("home"))
    return render_template("ticket.html", ticket=item)

@app.route("/admin")
def admin():
    with get_db() as db:
        tickets = db.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
    return render_template("admin.html", tickets=tickets)

@app.route("/routes")
def routes():
    return render_template("routes.html", stations=STATIONS)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
