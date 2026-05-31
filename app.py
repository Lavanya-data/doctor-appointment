# ============================================================
#  DOCTOR APPOINTMENT BOOKING SYSTEM
#  Developer : Setti Lavanya
#  Tech Stack: Python, Flask, SQLite, HTML, CSS, JavaScript
#
#  3 USER ROLES:
#  1. Patient  — Book, view, cancel appointments
#  2. Doctor   — View schedule, update appointment status
#  3. Admin    — Manage doctors, view all appointments
# ============================================================

from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime, date
import hashlib

app = Flask(__name__)
app.secret_key = "lavanya_doctor_app_secret_2026"
DATABASE = "hospital.db"

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    """Simple password hashing using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def init_db():
    conn = get_db()

    # Users table (patients, doctors, admin)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            email      TEXT    UNIQUE NOT NULL,
            password   TEXT    NOT NULL,
            role       TEXT    NOT NULL DEFAULT 'patient',
            phone      TEXT,
            created_at TEXT    NOT NULL
        )
    """)

    # Doctors table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER NOT NULL,
            specialization TEXT    NOT NULL,
            experience     TEXT,
            fee            INTEGER DEFAULT 500,
            available_days TEXT    DEFAULT 'Mon,Tue,Wed,Thu,Fri',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Appointments table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id   INTEGER NOT NULL,
            doctor_id    INTEGER NOT NULL,
            date         TEXT    NOT NULL,
            time_slot    TEXT    NOT NULL,
            reason       TEXT,
            status       TEXT    DEFAULT 'Pending',
            notes        TEXT,
            created_at   TEXT    NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES users(id),
            FOREIGN KEY (doctor_id)  REFERENCES doctors(id)
        )
    """)

    conn.commit()

    # Create default admin if not exists
    admin = conn.execute("SELECT id FROM users WHERE email='admin@hospital.com'").fetchone()
    if not admin:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("""
            INSERT INTO users (name,email,password,role,phone,created_at)
            VALUES (?,?,?,?,?,?)
        """, ("Admin", "admin@hospital.com", hash_password("admin123"), "admin", "9999999999", now))

        # Sample doctors
        doctors_data = [
            ("Dr. Lavanya Setti",  "lavanya@hospital.com", "General Physician",  "5 years",  300),
            ("Dr. Priya Sharma",   "priya@hospital.com",   "Dermatologist",      "7 years",  500),
            ("Dr. Anil Reddy",     "anil@hospital.com",    "Cardiologist",       "15 years", 800),
            ("Dr. Meena Devi",     "meena@hospital.com",   "Gynaecologist",      "12 years", 600),
            ("Dr. Suresh Babu",    "suresh@hospital.com",  "Orthopaedic",        "9 years",  550),
        ]
        for name, email, spec, exp, fee in doctors_data:
            conn.execute("""
                INSERT INTO users (name,email,password,role,phone,created_at)
                VALUES (?,?,?,?,?,?)
            """, (name, email, hash_password("doctor123"), "doctor", "8888888888", now))
            uid = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"]
            conn.execute("""
                INSERT INTO doctors (user_id,specialization,experience,fee)
                VALUES (?,?,?,?)
            """, (uid, spec, exp, fee))

        conn.commit()
    conn.close()

# ── HELPER: get logged in user ──
def current_user():
    if "user_id" not in session:
        return None
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    conn.close()
    return user

def login_required(role=None):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    if role and user["role"] != role:
        return redirect(url_for("dashboard"))
    return None

# ═══════════════════════════════
# AUTH ROUTES
# ═══════════════════════════════
@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email    = request.form.get("email","").strip()
        password = request.form.get("password","").strip()
        conn     = get_db()
        user     = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, hash_password(password))
        ).fetchone()
        conn.close()
        if user:
            session["user_id"] = user["id"]
            session["role"]    = user["role"]
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid email or password!")
    return render_template("login.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name     = request.form.get("name","").strip()
        email    = request.form.get("email","").strip()
        password = request.form.get("password","").strip()
        phone    = request.form.get("phone","").strip()
        try:
            conn = get_db()
            conn.execute("""
                INSERT INTO users (name,email,password,role,phone,created_at)
                VALUES (?,?,?,?,?,?)
            """, (name, email, hash_password(password), "patient", phone,
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except:
            return render_template("register.html", error="Email already registered!")
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ═══════════════════════════════
# DASHBOARD (role-based)
# ═══════════════════════════════
@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    conn = get_db()

    if user["role"] == "patient":
        appointments = conn.execute("""
            SELECT a.*, u.name as doctor_name, d.specialization, d.fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            JOIN users u ON d.user_id = u.id
            WHERE a.patient_id = ?
            ORDER BY a.date DESC, a.time_slot
        """, (user["id"],)).fetchall()
        doctors = conn.execute("""
            SELECT d.*, u.name, u.email, u.phone
            FROM doctors d JOIN users u ON d.user_id = u.id
        """).fetchall()
        stats = {
            "total":     len(appointments),
            "pending":   sum(1 for a in appointments if a["status"]=="Pending"),
            "confirmed": sum(1 for a in appointments if a["status"]=="Confirmed"),
            "completed": sum(1 for a in appointments if a["status"]=="Completed"),
        }
        conn.close()
        return render_template("patient_dashboard.html",
            user=user, appointments=appointments, doctors=doctors, stats=stats,
            today=date.today().strftime("%Y-%m-%d"))

    elif user["role"] == "doctor":
        doctor = conn.execute("SELECT * FROM doctors WHERE user_id=?", (user["id"],)).fetchone()
        if doctor:
            appointments = conn.execute("""
                SELECT a.*, u.name as patient_name, u.phone as patient_phone
                FROM appointments a
                JOIN users u ON a.patient_id = u.id
                WHERE a.doctor_id = ?
                ORDER BY a.date, a.time_slot
            """, (doctor["id"],)).fetchall()
            today_appts = [a for a in appointments if a["date"] == date.today().strftime("%Y-%m-%d")]
            stats = {
                "total": len(appointments),
                "today": len(today_appts),
                "pending":   sum(1 for a in appointments if a["status"]=="Pending"),
                "confirmed": sum(1 for a in appointments if a["status"]=="Confirmed"),
            }
            conn.close()
            return render_template("doctor_dashboard.html",
                user=user, doctor=doctor, appointments=appointments,
                today_appts=today_appts, stats=stats,
                today=date.today().strftime("%Y-%m-%d"))

    elif user["role"] == "admin":
        all_appts   = conn.execute("""
            SELECT a.*, u.name as patient_name, d2.name as doctor_name, d.specialization
            FROM appointments a
            JOIN users u  ON a.patient_id = u.id
            JOIN doctors d ON a.doctor_id = d.id
            JOIN users d2  ON d.user_id   = d2.id
            ORDER BY a.created_at DESC
        """).fetchall()
        all_doctors  = conn.execute("SELECT d.*,u.name,u.email FROM doctors d JOIN users u ON d.user_id=u.id").fetchall()
        all_patients = conn.execute("SELECT * FROM users WHERE role='patient' ORDER BY created_at DESC").fetchall()
        stats = {
            "total_appts":    len(all_appts),
            "total_doctors":  len(all_doctors),
            "total_patients": len(all_patients),
            "pending":        sum(1 for a in all_appts if a["status"]=="Pending"),
        }
        conn.close()
        return render_template("admin_dashboard.html",
            user=user, all_appts=all_appts, all_doctors=all_doctors,
            all_patients=all_patients, stats=stats)

    conn.close()
    return redirect(url_for("login"))

# ═══════════════════════════════
# PATIENT ROUTES
# ═══════════════════════════════
TIME_SLOTS = ["09:00 AM","10:00 AM","11:00 AM","12:00 PM",
              "02:00 PM","03:00 PM","04:00 PM","05:00 PM"]

@app.route("/book/<int:doctor_id>", methods=["GET","POST"])
def book(doctor_id):
    user = current_user()
    if not user or user["role"] != "patient":
        return redirect(url_for("login"))
    conn = get_db()
    doctor = conn.execute("""
        SELECT d.*, u.name, u.phone FROM doctors d JOIN users u ON d.user_id=u.id WHERE d.id=?
    """, (doctor_id,)).fetchone()

    if request.method == "POST":
        appt_date = request.form.get("date")
        time_slot = request.form.get("time_slot")
        reason    = request.form.get("reason","").strip()

        # Check slot not already booked
        existing = conn.execute("""
            SELECT id FROM appointments
            WHERE doctor_id=? AND date=? AND time_slot=? AND status != 'Cancelled'
        """, (doctor_id, appt_date, time_slot)).fetchone()

        if existing:
            booked_slots = conn.execute(
                "SELECT time_slot FROM appointments WHERE doctor_id=? AND date=? AND status!='Cancelled'",
                (doctor_id, appt_date)
            ).fetchall()
            booked = [b["time_slot"] for b in booked_slots]
            conn.close()
            return render_template("book.html", doctor=doctor, time_slots=TIME_SLOTS,
                booked_slots=booked, error="This slot is already booked! Please choose another.", today=date.today().strftime("%Y-%m-%d"))

        conn.execute("""
            INSERT INTO appointments (patient_id,doctor_id,date,time_slot,reason,status,created_at)
            VALUES (?,?,?,?,?,?,?)
        """, (user["id"], doctor_id, appt_date, time_slot, reason, "Pending",
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        return redirect(url_for("dashboard"))

    booked_slots = conn.execute(
        "SELECT time_slot FROM appointments WHERE doctor_id=? AND date=? AND status!='Cancelled'",
        (doctor_id, date.today().strftime("%Y-%m-%d"))
    ).fetchall()
    booked = [b["time_slot"] for b in booked_slots]
    conn.close()
    return render_template("book.html", doctor=doctor, time_slots=TIME_SLOTS,
        booked_slots=booked, error=None, today=date.today().strftime("%Y-%m-%d"))

@app.route("/cancel/<int:appt_id>")
def cancel(appt_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    conn = get_db()
    conn.execute("UPDATE appointments SET status='Cancelled' WHERE id=? AND patient_id=?",
                 (appt_id, user["id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

# ═══════════════════════════════
# DOCTOR ROUTES
# ═══════════════════════════════
@app.route("/update-appointment/<int:appt_id>/<status>")
def update_appointment(appt_id, status):
    user = current_user()
    if not user or user["role"] != "doctor":
        return redirect(url_for("login"))
    if status in ["Confirmed","Completed","Cancelled"]:
        conn = get_db()
        conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appt_id))
        conn.commit()
        conn.close()
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    init_db()
    print("✅ Hospital DB initialized!")
    print("\n🔑 LOGIN CREDENTIALS:")
    print("   Admin   → admin@hospital.com    / admin123")
    print("   Doctor  → lavanya@hospital.com  / doctor123")
    print("   Patient → Register yourself at /register")
    print("\n🚀 Open: http://127.0.0.1:5000")
    app.run(debug=True)
