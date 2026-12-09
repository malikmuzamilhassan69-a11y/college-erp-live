import os
import sqlite3
import urllib.parse
from datetime import datetime, date, timedelta
from functools import wraps

import requests
from flask import Flask, request, jsonify, send_from_directory, g
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))
DB_PATH = os.path.join(PROJECT_ROOT, "database", "college_erp.db")
SCHEMA_PATH = os.path.join(PROJECT_ROOT, "database", "schema.sql")
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR)
app.config["SECRET_KEY"] = os.environ.get("ERP_SECRET_KEY", "joyia-college-erp-super-secret-2026")
CORS(app, resources={r"/api/*": {"origins": "*"}})

serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])


def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db_and_seed():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    cur = conn.cursor()

    # Safe auto-migration for existing databases
    cols = [r["name"] for r in cur.execute("PRAGMA table_info(settings)").fetchall()]
    if "college_logo_url" not in cols:
        cur.execute("ALTER TABLE settings ADD COLUMN college_logo_url TEXT DEFAULT ''")

    # Seed dummy data only if students table is empty
    student_count = cur.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if student_count == 0:
        today = date.today()
        today_str = today.isoformat()
        tomorrow_str = (today + timedelta(days=1)).isoformat()
        day_after_str = (today + timedelta(days=2)).isoformat()
        next_week_str = (today + timedelta(days=5)).isoformat()
        yesterday_str = (today - timedelta(days=1)).isoformat()

        students_seed = [
            ("CS-101", "Ali Raza", "Muhammad Tariq", "BSCS-1", "A", "2025-2026", "0300-1112233", "923001112233", "ali.raza@college.edu", "Model Town, Lahore", "2025-09-01", 45000, "Lab & Library Fee", 2500, "active"),
            ("CS-102", "Ayesha Khan", "Imran Khan", "BSCS-1", "A", "2025-2026", "0301-2223344", "923012223344", "ayesha.k@college.edu", "Gulberg III, Lahore", "2025-09-01", 45000, "Lab & Sports Fee", 2500, "active"),
            ("CS-103", "Hamza Ahmed", "Nadeem Ahmed", "BSCS-1", "A", "2025-2026", "0302-3334455", "923023334455", "hamza@college.edu", "Johar Town, Lahore", "2025-09-02", 45000, "Lab & Library Fee", 2500, "active"),
            ("FSC-201", "Zainab Fatima", "Shahid Mehmood", "FSC-Pre-Eng-1", "A", "2025-2026", "0303-4445566", "923034445566", "zainab@college.edu", "DHA Phase 4, Lahore", "2025-09-03", 36000, "Science Lab & ID Card", 1800, "active"),
            ("FSC-202", "Usman Ghani", "Abdul Wahab", "FSC-Pre-Eng-1", "A", "2025-2026", "0304-5556677", "923045556677", "usman@college.edu", "Wapda Town, Lahore", "2025-09-04", 36000, "Science Lab & ID Card", 1800, "active"),
            ("ICS-301", "Bilal Hassan", "Riaz Hussain", "ICS-1", "B", "2025-2026", "0305-6667788", "923056667788", "bilal@college.edu", "Bahria Town, Lahore", "2025-09-05", 32000, "Computer Lab Charges", 1500, "active"),
            ("ICS-302", "Hira Noor", "Asif Iqbal", "ICS-1", "B", "2025-2026", "0306-7778899", "923067778899", "hira@college.edu", "Iqbal Town, Lahore", "2025-09-06", 32000, "Computer Lab Charges", 1500, "active"),
        ]
        cur.executemany(
            """INSERT INTO students (roll_no, full_name, father_name, class_name, section, session, phone, parent_whatsapp, email, address, admission_date, tuition_fee, other_charges_label, other_charges, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            students_seed,
        )

        users_seed = [
            ("admin", "Owner / Super Admin", "owner@apexcollege.edu", generate_password_hash("admin123"), "super_admin", None),
            ("collector", "Kamran Siddiqui (Fee & Admission)", "fees@apexcollege.edu", generate_password_hash("fee123"), "fee_collector", None),
            ("clerk", "Sajid Mehmood (Exam & Schedule Clerk)", "clerk@apexcollege.edu", generate_password_hash("clerk123"), "clerk", None),
            ("office", "Farhan Ali (Office Viewer)", "office@apexcollege.edu", generate_password_hash("office123"), "office", None),
            ("CS-101", "Ali Raza (Student)", "ali.raza@college.edu", generate_password_hash("student123"), "student", 1),
        ]
        cur.executemany(
            """INSERT INTO users (username, full_name, email, password_hash, role, student_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            users_seed,
        )

        fees_seed = [
            (1, "Total Course Fee / Term 1", 45000, 2500, "Lab & Library Fee", 0, 0, 0, "", 47500, 47500, "paid", today_str, today_str, "RCP-1001", "Kamran Siddiqui"),
            (2, "Total Course Fee / Term 1", 45000, 2500, "Lab & Sports Fee", 0, 0, 0, "", 47500, 47500, "paid", today_str, today_str, "RCP-1002", "Kamran Siddiqui"),
            (3, "Total Course Fee / Term 1", 45000, 2500, "Lab & Library Fee", 1, 5.0, 2375, "Late Fee Fine (5%)", 49875, 0, "unpaid", yesterday_str, None, "", ""),
            (4, "Total Course Fee / Term 1", 36000, 1800, "Science Lab & ID Card", 0, 0, 0, "", 37800, 37800, "paid", today_str, today_str, "RCP-1003", "Kamran Siddiqui"),
            (5, "Total Course Fee / Term 1", 36000, 1800, "Science Lab & ID Card", 1, 5.0, 1890, "Late Submission Fine (5%)", 39690, 15000, "partial", yesterday_str, today_str, "RCP-1004", "Kamran Siddiqui"),
            (6, "Total Course Fee / Term 1", 32000, 1500, "Computer Lab Charges", 0, 0, 0, "", 33500, 0, "unpaid", today_str, None, "", ""),
            (7, "Total Course Fee / Term 1", 32000, 1500, "Computer Lab Charges", 0, 0, 0, "", 33500, 33500, "paid", today_str, today_str, "RCP-1005", "Kamran Siddiqui"),
        ]
        cur.executemany(
            """INSERT INTO fee_records (student_id, month_title, tuition_amount, other_charges, other_charges_note, fine_enabled, fine_percent, fine_amount, fine_reason, total_payable, paid_amount, status, due_date, paid_date, receipt_no, collected_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            fees_seed,
        )

        # Seed Fee Payment Logs
        pay_logs_seed = [
            (1, 1, 47500, today_str, "RCP-1001", "Kamran Siddiqui", "Full Course Fee Paid"),
            (2, 2, 47500, today_str, "RCP-1002", "Kamran Siddiqui", "Full Course Fee Paid"),
            (4, 4, 37800, today_str, "RCP-1003", "Kamran Siddiqui", "Full Course Fee Paid"),
            (5, 5, 15000, today_str, "RCP-1004", "Kamran Siddiqui", "1st Installment Received"),
            (7, 7, 33500, today_str, "RCP-1005", "Kamran Siddiqui", "Full Course Fee Paid"),
        ]
        cur.executemany(
            """INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            pay_logs_seed,
        )

        teachers_seed = [
            ("TCH-01", "Prof. Dr. Tariq Jamil", "PhD Computer Science", "Computer Science", "Artificial Intelligence & Python", "0321-9001122", "tariq.jamil@apexcollege.edu", "2020-02-15", 115000, "Senior Professor with 14 years of university teaching experience."),
            ("TCH-02", "Prof. Sanaullah Malik", "M.Phil Physics", "Science", "Applied Physics", "0322-8002233", "sanaullah@apexcollege.edu", "2021-08-10", 85000, "Head of Physics Department & Lab Supervisor."),
            ("TCH-03", "Ms. Sadia Pervaiz", "MS Mathematics", "Mathematics", "Calculus & Linear Algebra", "0323-7003344", "sadia.p@apexcollege.edu", "2022-01-05", 78000, "Specialist in Engineering & Computing Mathematics."),
            ("TCH-04", "Mr. Salman Qureshi", "MS Software Engineering", "Computer Science", "Database Systems & Web Dev", "0324-6004455", "salman.q@apexcollege.edu", "2023-03-12", 82000, "Industry practitioner & Full-Stack instructor."),
        ]
        cur.executemany(
            """INSERT INTO teachers (emp_code, full_name, qualification, department, main_subject, phone, email, joining_date, salary, bio)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            teachers_seed,
        )

        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        timetable_seed = []
        for d in days:
            timetable_seed.extend([
                (1, d, "08:30", "09:30", "Programming Fundamentals", "BSCS-1", "Room 101"),
                (1, d, "10:00", "11:00", "Artificial Intelligence", "BSCS-1", "AI Lab-2"),
                (1, d, "12:00", "13:00", "Python Workshop", "ICS-1", "CS Lab-1"),
                (2, d, "08:30", "09:30", "Mechanics & Waves", "FSC-Pre-Eng-1", "Room 204"),
                (2, d, "11:00", "12:00", "Applied Physics Lab", "FSC-Pre-Eng-1", "Physics Lab"),
                (3, d, "09:30", "10:30", "Calculus & Analytical Geometry", "BSCS-1", "Room 102"),
                (3, d, "11:30", "12:30", "Differential Equations", "FSC-Pre-Eng-1", "Room 205"),
                (4, d, "09:00", "10:00", "Database Management Systems", "ICS-1", "CS Lab-1"),
                (4, d, "13:00", "14:00", "Web Engineering", "BSCS-1", "Room 105"),
            ])
        cur.executemany(
            """INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            timetable_seed,
        )

        att_seed = [
            (1, "BSCS-1", yesterday_str, "Present", "clerk"),
            (2, "BSCS-1", yesterday_str, "Present", "clerk"),
            (3, "BSCS-1", yesterday_str, "Absent", "clerk"),
            (4, "FSC-Pre-Eng-1", yesterday_str, "Present", "clerk"),
            (5, "FSC-Pre-Eng-1", yesterday_str, "Present", "clerk"),
            (6, "ICS-1", yesterday_str, "Present", "clerk"),
            (7, "ICS-1", yesterday_str, "Leave", "clerk"),
        ]
        cur.executemany(
            "INSERT INTO attendance (student_id, class_name, att_date, status, marked_by) VALUES (?, ?, ?, ?, ?)",
            att_seed,
        )
        cur.executemany(
            "INSERT INTO attendance_locks (class_name, att_date, locked_by) VALUES (?, ?, ?)",
            [("BSCS-1", yesterday_str, "clerk"), ("FSC-Pre-Eng-1", yesterday_str, "clerk"), ("ICS-1", yesterday_str, "clerk")],
        )

        msg1 = "Assalam-o-Alaikum! Progress Report for Ali Raza (Roll: CS-101) - Mid-Term Exam 2026: Obtained 442/500 (88.4% - Grade A+). Keep it up!"
        wa1 = f"https://wa.me/923001112233?text={urllib.parse.quote(msg1)}"
        cur.execute(
            """INSERT INTO results (
                student_id, exam_title,
                sub1_name, sub1_total, sub1_obt, sub2_name, sub2_total, sub2_obt,
                sub3_name, sub3_total, sub3_obt, sub4_name, sub4_total, sub4_obt,
                sub5_name, sub5_total, sub5_obt, sub6_name, sub6_total, sub6_obt,
                sub7_name, sub7_total, sub7_obt, sub8_name, sub8_total, sub8_obt,
                sub9_name, sub9_total, sub9_obt, sub10_name, sub10_total, sub10_obt,
                grand_total, grand_obtained, percentage, grade, whatsapp_status, whatsapp_link, entered_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                1, "Mid-Term Exam 2026",
                "Python Programming", 100, 92, "Calculus", 100, 86,
                "Digital Logic", 100, 88, "English Comp", 100, 84, "Islamic Studies", 100, 92,
                "", 0, 0, "", 0, 0, "", 0, 0, "", 0, 0, "", 0, 0,
                500, 442, 88.4, "A+", "Sent (Demo Ready)", wa1, "clerk"
            )
        )
        cur.execute(
            "INSERT INTO whatsapp_logs (student_id, parent_phone, message_text, wa_link, delivery_mode, status) VALUES (?, ?, ?, ?, ?, ?)",
            (1, "923001112233", msg1, wa1, "Instant Link Ready", "Sent (Demo Ready)")
        )

        tests_seed = [
            ("BSCS-1", "Python Programming", "Chapter 1-4: Loops, Functions, Dictionaries & File Handling", today_str, "10:00 AM", "11:30 AM", "CS Hall A", "clerk"),
            ("FSC-Pre-Eng-1", "Applied Physics", "Newton's Laws, Work, Energy & Momentum", today_str, "11:30 AM", "01:00 PM", "Room 204", "clerk"),
            ("ICS-1", "Database Systems", "ERD Modeling, Normalization (1NF-3NF) & SQL Queries", tomorrow_str, "09:30 AM", "11:00 AM", "CS Lab-1", "clerk"),
            ("BSCS-1", "Calculus & Geometry", "Limits, Continuity & Derivatives (Ex 2.1 - 2.5)", day_after_str, "09:00 AM", "10:30 AM", "Room 102", "clerk"),
        ]
        cur.executemany(
            """INSERT INTO test_schedules (class_name, subject, syllabus, test_date, start_time, end_time, room_no, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            tests_seed,
        )

        events_seed = [
            ("Annual Science & AI Expo 2026", tomorrow_str, "10:00 AM", "Main Auditorium", "Students will showcase AI, Robotics, and Web Engineering projects.", "clerk"),
            ("Parent-Teacher Progress Meeting", next_week_str, "09:30 AM", "College Lawn & Classrooms", "Discussion on Mid-Term results, attendance, and upcoming finals.", "clerk"),
        ]
        cur.executemany(
            "INSERT INTO events (title, event_date, event_time, venue, description, created_by) VALUES (?, ?, ?, ?, ?, ?)",
            events_seed,
        )
    else:
        # Ensure fee_payments_log has entries if upgrading from older DB
        log_cnt = cur.execute("SELECT COUNT(*) FROM fee_payments_log").fetchone()[0]
        if log_cnt == 0:
            paid_rows = cur.execute("SELECT * FROM fee_records WHERE paid_amount > 0").fetchall()
            for fr in paid_rows:
                cur.execute(
                    "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (fr["id"], fr["student_id"], fr["paid_amount"], fr["paid_date"] or date.today().isoformat(), fr["receipt_no"] or f"RCP-{fr['id']}", fr["collected_by"] or "Staff", fr["month_title"])
                )

    conn.commit()
    conn.close()


# --- AUTH HELPERS ---
def get_current_user():
    auth_header = request.headers.get("Authorization", "")
    token = ""
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    elif request.args.get("token"):
        token = request.args.get("token")

    if not token:
        return None
    try:
        data = serializer.loads(token, max_age=86400 * 7)
        db = get_db()
        user = db.execute("SELECT id, username, full_name, email, role, student_id, is_active FROM users WHERE id = ?", (data["user_id"],)).fetchone()
        if user and user["is_active"] == 1:
            return dict(user)
    except (BadSignature, SignatureExpired):
        return None
    return None


def login_required(roles=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required. Please login."}), 401
            if roles and user["role"] not in roles:
                return jsonify({"error": f"Access Denied: Role ({user['role']}) cannot perform this action."}), 403
            g.current_user = user
            return f(*args, **kwargs)
        return wrapper
    return decorator


def calc_grade(pct):
    if pct >= 85: return "A+"
    elif pct >= 75: return "A"
    elif pct >= 65: return "B"
    elif pct >= 55: return "C"
    elif pct >= 40: return "D"
    return "F"


# --- FRONTEND & PUBLIC BRANDING ---
@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api/branding", methods=["GET"])
def api_branding():
    db = get_db()
    s = dict(db.execute("SELECT college_name, college_logo_url, current_session FROM settings WHERE id = 1").fetchone())
    return jsonify(s)


# --- AUTH ROUTES ---
@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password."}), 401

    token = serializer.dumps({"user_id": user["id"], "role": user["role"]})
    settings = dict(db.execute("SELECT college_name, college_logo_url, current_session, default_fine_percent FROM settings WHERE id = 1").fetchone())

    return jsonify({
        "token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
            "student_id": user["student_id"],
        },
        "college": settings
    })


@app.route("/api/auth/me", methods=["GET"])
@login_required()
def api_me():
    db = get_db()
    settings = dict(db.execute("SELECT college_name, college_logo_url, current_session, default_fine_percent FROM settings WHERE id = 1").fetchone())
    return jsonify({"user": g.current_user, "college": settings})


@app.route("/api/auth/reset-password", methods=["POST"])
def api_reset_password():
    data = request.get_json() or {}
    db = get_db()
    current_user = get_current_user()
    new_password = (data.get("new_password") or "").strip()

    if len(new_password) < 4:
        return jsonify({"error": "New password must be at least 4 characters long."}), 400

    if current_user and current_user["role"] == "super_admin" and data.get("target_username"):
        target = db.execute("SELECT id FROM users WHERE username = ?", (data["target_username"].strip(),)).fetchone()
        if not target:
            return jsonify({"error": "Target user not found."}), 404
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), target["id"]))
        db.commit()
        return jsonify({"message": f"Password reset successfully for {data['target_username']}."})

    if current_user:
        old_password = data.get("old_password") or ""
        user_row = db.execute("SELECT * FROM users WHERE id = ?", (current_user["id"],)).fetchone()
        if not check_password_hash(user_row["password_hash"], old_password):
            return jsonify({"error": "Current password is incorrect."}), 400
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), current_user["id"]))
        db.commit()
        return jsonify({"message": "Your password has been updated successfully."})

    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    user_row = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not user_row or (user_row["email"] or "").lower() != email:
        return jsonify({"error": "Username and registered email do not match."}), 400

    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), user_row["id"]))
    db.commit()
    return jsonify({"message": "Password reset successfully! You can now log in."})


@app.route("/api/users", methods=["GET", "POST"])
@login_required(["super_admin"])
def api_users():
    db = get_db()
    if request.method == "GET":
        rows = db.execute("SELECT id, username, full_name, email, role, student_id, is_active, created_at FROM users ORDER BY id DESC").fetchall()
        return jsonify([dict(r) for r in rows])

    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    full_name = (data.get("full_name") or "").strip()
    password = (data.get("password") or "").strip()
    role = data.get("role")
    email = (data.get("email") or "").strip()

    if not username or not full_name or not password or role not in ("super_admin", "fee_collector", "clerk", "office", "student"):
        return jsonify({"error": "Valid username, full name, password, and role are required."}), 400

    try:
        db.execute(
            "INSERT INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, ?)",
            (username, full_name, email, generate_password_hash(password), role),
        )
        db.commit()
        return jsonify({"message": "User created successfully."}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists."}), 400


# --- DASHBOARD ---
@app.route("/api/dashboard", methods=["GET"])
@login_required()
def api_dashboard():
    db = get_db()
    settings = dict(db.execute("SELECT college_name, college_logo_url, current_session, default_fine_percent FROM settings WHERE id = 1").fetchone())

    total_active = db.execute("SELECT COUNT(*) FROM students WHERE status = 'active'").fetchone()[0]
    att_stats = db.execute("SELECT COUNT(*) as total, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present FROM attendance").fetchone()
    overall_att_pct = round((att_stats["present"] / att_stats["total"]) * 100, 1) if att_stats["total"] else 0.0

    class_att_rows = db.execute(
        """SELECT class_name, COUNT(*) as total, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present
           FROM attendance GROUP BY class_name"""
    ).fetchall()
    class_attendance = [
        {"class_name": r["class_name"], "percentage": round((r["present"] / r["total"]) * 100, 1) if r["total"] else 0}
        for r in class_att_rows
    ]

    fee_totals = db.execute(
        "SELECT COALESCE(SUM(total_payable),0) as receivable, COALESCE(SUM(paid_amount),0) as collected FROM fee_records"
    ).fetchone()
    receivable = round(fee_totals["receivable"], 2)
    collected = round(fee_totals["collected"], 2)
    balance = round(receivable - collected, 2)

    paid_students_count = db.execute(
        """SELECT COUNT(DISTINCT student_id) FROM fee_records
           WHERE student_id NOT IN (SELECT student_id FROM fee_records WHERE status != 'paid')"""
    ).fetchone()[0]

    defaulters_rows = db.execute(
        """SELECT s.id, s.roll_no, s.full_name, s.class_name, s.parent_whatsapp,
                  SUM(f.total_payable) as total_due,
                  SUM(f.paid_amount) as total_paid,
                  SUM(f.total_payable - f.paid_amount) as remaining_balance
           FROM fee_records f
           JOIN students s ON s.id = f.student_id
           WHERE f.status != 'paid'
           GROUP BY s.id
           HAVING remaining_balance > 0
           ORDER BY remaining_balance DESC"""
    ).fetchall()
    defaulters_list = [dict(r) for r in defaulters_rows]

    today_str = date.today().isoformat()
    todays_tests = [dict(r) for r in db.execute("SELECT * FROM test_schedules WHERE test_date = ? ORDER BY start_time", (today_str,)).fetchall()]
    upcoming_events = [dict(r) for r in db.execute("SELECT * FROM events WHERE event_date >= ? ORDER BY event_date LIMIT 5", (today_str,)).fetchall()]
    class_strength = [dict(r) for r in db.execute("SELECT class_name, COUNT(*) as count FROM students WHERE status = 'active' GROUP BY class_name").fetchall()]

    return jsonify({
        "college_name": settings["college_name"],
        "college_logo_url": settings["college_logo_url"],
        "current_session": settings["current_session"],
        "total_active_students": total_active,
        "overall_attendance_pct": overall_att_pct,
        "class_attendance": class_attendance,
        "fee_summary": {
            "receivable": receivable,
            "collected": collected,
            "balance": balance,
            "paid_students_count": paid_students_count,
            "defaulters_count": len(defaulters_list),
        },
        "defaulters_list": defaulters_list,
        "todays_tests": todays_tests,
        "upcoming_events": upcoming_events,
        "class_strength": class_strength,
    })


# --- STUDENTS & ADMISSIONS ---
@app.route("/api/students", methods=["GET", "POST"])
@login_required()
def api_students():
    db = get_db()
    user = g.current_user

    if request.method == "GET":
        q = (request.args.get("q") or "").strip()
        class_filter = (request.args.get("class_name") or "").strip()
        if user["role"] == "student":
            rows = db.execute("SELECT * FROM students WHERE id = ?", (user["student_id"],)).fetchall()
            return jsonify([dict(r) for r in rows])

        query = "SELECT * FROM students WHERE 1=1"
        params = []
        if q:
            query += " AND (roll_no LIKE ? OR full_name LIKE ? OR father_name LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q, like_q])
        if class_filter:
            query += " AND class_name = ?"
            params.append(class_filter)
        query += " ORDER BY id DESC"
        return jsonify([dict(r) for r in db.execute(query, params).fetchall()])

    if user["role"] not in ("super_admin", "fee_collector"):
        return jsonify({"error": "Access Denied: Only Fee/Admission Officer or Super Admin can admit students."}), 403

    data = request.get_json() or {}
    for field in ["roll_no", "full_name", "father_name", "class_name", "phone", "parent_whatsapp"]:
        if not (data.get(field) or "").strip():
            return jsonify({"error": f"Field '{field}' is required."}), 400

    settings = db.execute("SELECT current_session FROM settings WHERE id = 1").fetchone()
    session = (data.get("session") or settings["current_session"]).strip()
    total_course_fee = float(data.get("tuition_fee") or 0)
    other_charges = float(data.get("other_charges") or 0)
    other_charges_label = (data.get("other_charges_label") or "Other Charges").strip()
    admission_date = data.get("admission_date") or date.today().isoformat()

    try:
        cur = db.cursor()
        cur.execute(
            """INSERT INTO students (roll_no, full_name, father_name, class_name, section, session, phone, parent_whatsapp, email, address, admission_date, tuition_fee, other_charges_label, other_charges, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')""",
            (
                data["roll_no"].strip(), data["full_name"].strip(), data["father_name"].strip(),
                data["class_name"].strip(), (data.get("section") or "A").strip(), session,
                data["phone"].strip(), data["parent_whatsapp"].strip(),
                (data.get("email") or "").strip(), (data.get("address") or "").strip(),
                admission_date, total_course_fee, other_charges_label, other_charges,
            ),
        )
        student_id = cur.lastrowid

        fine_enabled = 1 if data.get("fine_enabled") else 0
        fine_percent = float(data.get("fine_percent") or 0) if fine_enabled else 0.0
        base_total = total_course_fee + other_charges
        fine_amount = round(base_total * (fine_percent / 100.0), 2) if fine_enabled else 0.0
        total_payable = round(base_total + fine_amount, 2)
        paid_now = float(data.get("paid_now") or 0)

        fee_status = "paid" if (paid_now >= total_payable and total_payable > 0) else ("partial" if paid_now > 0 else "unpaid")
        receipt_no = f"RCP-{1000 + student_id}" if paid_now > 0 else ""

        cur.execute(
            """INSERT INTO fee_records (student_id, month_title, tuition_amount, other_charges, other_charges_note, fine_enabled, fine_percent, fine_amount, fine_reason, total_payable, paid_amount, status, due_date, paid_date, receipt_no, collected_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                student_id, f"Total Fee / {session}", total_course_fee, other_charges, other_charges_label,
                fine_enabled, fine_percent, fine_amount, (data.get("fine_reason") or "").strip(),
                total_payable, paid_now, fee_status, admission_date,
                date.today().isoformat() if paid_now > 0 else None,
                receipt_no, user["full_name"] if paid_now > 0 else "",
            ),
        )
        fee_record_id = cur.lastrowid

        if paid_now > 0:
            cur.execute(
                "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fee_record_id, student_id, paid_now, date.today().isoformat(), receipt_no, user["full_name"], "Paid at Admission"),
            )

        cur.execute(
            """INSERT OR IGNORE INTO users (username, full_name, email, password_hash, role, student_id)
               VALUES (?, ?, ?, ?, 'student', ?)""",
            (data["roll_no"].strip(), f"{data['full_name'].strip()} (Student)", (data.get("email") or "").strip(), generate_password_hash("student123"), student_id),
        )
        db.commit()
        return jsonify({"message": "Student admitted! Total Fee challan generated & portal login ready (Pass: student123).", "id": student_id}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Roll Number already exists."}), 400


@app.route("/api/students/<int:student_id>", methods=["GET"])
@login_required()
def api_student_profile(student_id):
    user = g.current_user
    if user["role"] == "student" and user["student_id"] != student_id:
        return jsonify({"error": "Access Denied."}), 403

    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        return jsonify({"error": "Student not found."}), 404

    fees = [dict(r) for r in db.execute("SELECT * FROM fee_records WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()]
    attendance = [dict(r) for r in db.execute("SELECT * FROM attendance WHERE student_id = ? ORDER BY att_date DESC", (student_id,)).fetchall()]
    results = [dict(r) for r in db.execute("SELECT * FROM results WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()]
    total_att = len(attendance)
    present_att = sum(1 for a in attendance if a["status"] == "Present")
    att_pct = round((present_att / total_att) * 100, 1) if total_att else 0.0

    return jsonify({"student": dict(student), "fees": fees, "attendance": attendance, "attendance_pct": att_pct, "results": results})


# --- FEES, SEARCH BY ROLL NO, PAYMENT HISTORY & VOUCHERS ---
@app.route("/api/fees", methods=["GET"])
@login_required()
def api_get_fees():
    db = get_db()
    user = g.current_user
    status_filter = (request.args.get("status") or "").strip()
    q = (request.args.get("q") or "").strip()

    query = """SELECT f.*, s.roll_no, s.full_name, s.father_name, s.class_name, s.section, s.session, s.parent_whatsapp
               FROM fee_records f
               JOIN students s ON s.id = f.student_id
               WHERE 1=1"""
    params = []

    if user["role"] == "student":
        query += " AND f.student_id = ?"
        params.append(user["student_id"])
    if status_filter:
        query += " AND f.status = ?"
        params.append(status_filter)
    if q:
        query += " AND (s.roll_no LIKE ? OR s.full_name LIKE ?)"
        params.extend([f"%{q}%", f"%{q}%"])

    query += " ORDER BY f.id DESC"
    records = [dict(r) for r in db.execute(query, params).fetchall()]

    # Payment history log
    log_query = """SELECT p.*, s.roll_no, s.full_name, s.class_name, f.month_title
                   FROM fee_payments_log p
                   JOIN students s ON s.id = p.student_id
                   JOIN fee_records f ON f.id = p.fee_record_id
                   WHERE 1=1"""
    log_params = []
    if user["role"] == "student":
        log_query += " AND p.student_id = ?"
        log_params.append(user["student_id"])
    if q:
        log_query += " AND (s.roll_no LIKE ? OR s.full_name LIKE ?)"
        log_params.extend([f"%{q}%", f"%{q}%"])
    log_query += " ORDER BY p.id DESC LIMIT 50"
    payment_logs = [dict(l) for l in db.execute(log_query, log_params).fetchall()]

    return jsonify({"records": records, "payment_logs": payment_logs})


@app.route("/api/fees/invoice", methods=["POST"])
@login_required(["super_admin", "fee_collector"])
def api_create_fee_invoice():
    data = request.get_json() or {}
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id = ?", (data.get("student_id"),)).fetchone()
    if not student:
        return jsonify({"error": "Student not found."}), 404

    month_title = (data.get("month_title") or "Fee Challan").strip()
    tuition_amount = float(data.get("tuition_amount") if data.get("tuition_amount") is not None else student["tuition_fee"])
    other_charges = float(data.get("other_charges") or 0)
    other_charges_note = (data.get("other_charges_note") or "").strip()

    fine_enabled = 1 if data.get("fine_enabled") else 0
    fine_percent = float(data.get("fine_percent") or 0) if fine_enabled else 0.0
    base = tuition_amount + other_charges
    fine_amount = round(base * (fine_percent / 100.0), 2) if fine_enabled else 0.0
    total_payable = round(base + fine_amount, 2)
    paid_amount = float(data.get("paid_amount") or 0)

    status = "paid" if paid_amount >= total_payable and total_payable > 0 else ("partial" if paid_amount > 0 else "unpaid")
    receipt_no = f"RCP-{int(datetime.now().timestamp()) % 100000}" if paid_amount > 0 else ""

    cur = db.cursor()
    cur.execute(
        """INSERT INTO fee_records (student_id, month_title, tuition_amount, other_charges, other_charges_note, fine_enabled, fine_percent, fine_amount, fine_reason, total_payable, paid_amount, status, due_date, paid_date, receipt_no, collected_by)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            student["id"], month_title, tuition_amount, other_charges, other_charges_note,
            fine_enabled, fine_percent, fine_amount, (data.get("fine_reason") or "").strip(),
            total_payable, paid_amount, status, data.get("due_date") or date.today().isoformat(),
            date.today().isoformat() if paid_amount > 0 else None,
            receipt_no, g.current_user["full_name"] if paid_amount > 0 else ""
        ),
    )
    fid = cur.lastrowid
    if paid_amount > 0:
        cur.execute(
            "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (fid, student["id"], paid_amount, date.today().isoformat(), receipt_no, g.current_user["full_name"], month_title),
        )
    db.commit()
    return jsonify({"message": "Fee voucher/challan generated successfully."}), 201


@app.route("/api/fees/collect/<int:fee_id>", methods=["POST"])
@login_required(["super_admin", "fee_collector"])
def api_collect_fee(fee_id):
    data = request.get_json() or {}
    db = get_db()
    fee = db.execute("SELECT * FROM fee_records WHERE id = ?", (fee_id,)).fetchone()
    if not fee:
        return jsonify({"error": "Fee record not found."}), 404

    fine_enabled = 1 if data.get("fine_enabled") else fee["fine_enabled"]
    fine_percent = float(data.get("fine_percent") if data.get("fine_enabled") else fee["fine_percent"])
    base = fee["tuition_amount"] + fee["other_charges"]
    fine_amount = round(base * (fine_percent / 100.0), 2) if fine_enabled else 0.0
    total_payable = round(base + fine_amount, 2)

    pay_amount = float(data.get("pay_amount") or 0)
    if pay_amount <= 0:
        return jsonify({"error": "Payment amount must be greater than 0."}), 400

    new_paid = min(total_payable, round(fee["paid_amount"] + pay_amount, 2))
    status = "paid" if new_paid >= total_payable else "partial"
    receipt_no = f"RCP-{fee_id}-{int(datetime.now().timestamp()) % 10000}"

    db.execute(
        """UPDATE fee_records
           SET fine_enabled = ?, fine_percent = ?, fine_amount = ?, fine_reason = ?,
               total_payable = ?, paid_amount = ?, status = ?, paid_date = ?, receipt_no = ?, collected_by = ?
           WHERE id = ?""",
        (
            fine_enabled, fine_percent, fine_amount, (data.get("fine_reason") or fee["fine_reason"] or ""),
            total_payable, new_paid, status, date.today().isoformat(), receipt_no, g.current_user["full_name"], fee_id
        ),
    )
    db.execute(
        "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (fee_id, fee["student_id"], pay_amount, date.today().isoformat(), receipt_no, g.current_user["full_name"], fee["month_title"]),
    )
    db.commit()
    return jsonify({"message": f"Fee submitted! Voucher Receipt: {receipt_no}", "receipt_no": receipt_no})


# --- TEACHERS & LIVE TIMETABLE ---
@app.route("/api/teachers", methods=["GET", "POST"])
@login_required()
def api_teachers():
    db = get_db()
    user = g.current_user
    if request.method == "GET":
        teachers = [dict(r) for r in db.execute("SELECT * FROM teachers ORDER BY id DESC").fetchall()]
        for t in teachers:
            t["timetable"] = [dict(x) for x in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? ORDER BY day_of_week, start_time", (t["id"],)).fetchall()]
        return jsonify(teachers)

    if user["role"] not in ("super_admin", "fee_collector"):
        return jsonify({"error": "Access Denied."}), 403

    data = request.get_json() or {}
    for req in ["emp_code", "full_name", "qualification", "department", "main_subject", "phone"]:
        if not (data.get(req) or "").strip():
            return jsonify({"error": f"Field '{req}' is required."}), 400

    try:
        cur = db.cursor()
        cur.execute(
            """INSERT INTO teachers (emp_code, full_name, qualification, department, main_subject, phone, email, joining_date, salary, bio)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["emp_code"].strip(), data["full_name"].strip(), data["qualification"].strip(),
                data["department"].strip(), data["main_subject"].strip(), data["phone"].strip(),
                (data.get("email") or "").strip(), data.get("joining_date") or date.today().isoformat(),
                float(data.get("salary") or 0), (data.get("bio") or "").strip(),
            ),
        )
        teacher_id = cur.lastrowid
        for slot in (data.get("timetable") or []):
            if slot.get("start_time") and slot.get("end_time") and slot.get("room_no"):
                cur.execute(
                    "INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (teacher_id, slot.get("day_of_week") or datetime.now().strftime("%A"), slot["start_time"], slot["end_time"], slot.get("subject") or data["main_subject"], slot.get("class_name") or "BSCS-1", slot["room_no"]),
                )
        db.commit()
        return jsonify({"message": "Teacher & timetable saved successfully.", "id": teacher_id}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Employee code already exists."}), 400


@app.route("/api/teachers/<int:teacher_id>", methods=["PUT", "DELETE"])
@login_required(["super_admin", "fee_collector"])
def api_edit_teacher(teacher_id):
    db = get_db()
    teacher = db.execute("SELECT * FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
    if not teacher:
        return jsonify({"error": "Teacher not found."}), 404
    if request.method == "DELETE":
        db.execute("DELETE FROM teachers WHERE id = ?", (teacher_id,))
        db.commit()
        return jsonify({"message": "Teacher deleted."})

    data = request.get_json() or {}
    db.execute(
        """UPDATE teachers SET full_name=?, qualification=?, department=?, main_subject=?, phone=?, email=?, joining_date=?, salary=?, bio=? WHERE id=?""",
        (
            (data.get("full_name") or teacher["full_name"]).strip(),
            (data.get("qualification") or teacher["qualification"]).strip(),
            (data.get("department") or teacher["department"]).strip(),
            (data.get("main_subject") or teacher["main_subject"]).strip(),
            (data.get("phone") or teacher["phone"]).strip(),
            (data.get("email") if data.get("email") is not None else teacher["email"]).strip(),
            data.get("joining_date") or teacher["joining_date"],
            float(data.get("salary") if data.get("salary") is not None else teacher["salary"]),
            (data.get("bio") if data.get("bio") is not None else teacher["bio"]).strip(),
            teacher_id,
        ),
    )
    if "timetable" in data and isinstance(data["timetable"], list):
        db.execute("DELETE FROM teacher_timetable WHERE teacher_id = ?", (teacher_id,))
        for slot in data["timetable"]:
            if slot.get("start_time") and slot.get("end_time") and slot.get("room_no"):
                db.execute(
                    "INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (teacher_id, slot.get("day_of_week") or "Monday", slot["start_time"], slot["end_time"], slot.get("subject") or teacher["main_subject"], slot.get("class_name") or "BSCS-1", slot["room_no"]),
                )
    db.commit()
    return jsonify({"message": "Teacher profile & timetable updated."})


@app.route("/api/teachers/search", methods=["GET"])
@login_required()
def api_search_teacher_today():
    q = (request.args.get("q") or "").strip()
    if not q: return jsonify([])
    db = get_db()
    today_day = datetime.now().strftime("%A")
    now_hhmm = datetime.now().strftime("%H:%M")
    teachers = db.execute("SELECT * FROM teachers WHERE full_name LIKE ? OR emp_code LIKE ?", (f"%{q}%", f"%{q}%")).fetchall()
    output = []
    for t in teachers:
        slots = [dict(s) for s in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? AND day_of_week = ? ORDER BY start_time", (t["id"], today_day)).fetchall()]
        current_slot = None
        for s in slots:
            s["is_current"] = bool(s["start_time"] <= now_hhmm <= s["end_time"])
            if s["is_current"]: current_slot = s
        output.append({"teacher": dict(t), "today_day": today_day, "current_time": now_hhmm, "current_slot": current_slot, "today_timetable": slots})
    return jsonify(output)


# --- ATTENDANCE ---
@app.route("/api/attendance", methods=["GET"])
@login_required()
def api_get_attendance():
    db = get_db()
    user = g.current_user
    class_name = (request.args.get("class_name") or "").strip()
    att_date = (request.args.get("att_date") or date.today().isoformat()).strip()

    if user["role"] == "student":
        rows = db.execute("SELECT * FROM attendance WHERE student_id = ? ORDER BY att_date DESC", (user["student_id"],)).fetchall()
        return jsonify({"locked": True, "student_only": True, "records": [dict(r) for r in rows]})

    if not class_name:
        classes = [r["class_name"] for r in db.execute("SELECT DISTINCT class_name FROM students WHERE status = 'active'").fetchall()]
        return jsonify({"classes": classes})

    lock = db.execute("SELECT * FROM attendance_locks WHERE class_name = ? AND att_date = ?", (class_name, att_date)).fetchone()
    students = db.execute("SELECT id, roll_no, full_name, class_name FROM students WHERE class_name = ? AND status = 'active' ORDER BY roll_no", (class_name,)).fetchall()
    existing = {r["student_id"]: r["status"] for r in db.execute("SELECT student_id, status FROM attendance WHERE class_name = ? AND att_date = ?", (class_name, att_date)).fetchall()}

    records = [{"student_id": s["id"], "roll_no": s["roll_no"], "full_name": s["full_name"], "status": existing.get(s["id"], "Present")} for s in students]
    return jsonify({"class_name": class_name, "att_date": att_date, "locked": bool(lock), "locked_info": dict(lock) if lock else None, "records": records})


@app.route("/api/attendance/mark", methods=["POST"])
@login_required(["super_admin", "clerk", "fee_collector"])
def api_mark_attendance():
    data = request.get_json() or {}
    class_name = (data.get("class_name") or "").strip()
    att_date = (data.get("att_date") or date.today().isoformat()).strip()
    entries = data.get("entries") or []
    if not class_name or not entries:
        return jsonify({"error": "Class name and entries are required."}), 400

    db = get_db()
    lock = db.execute("SELECT * FROM attendance_locks WHERE class_name = ? AND att_date = ?", (class_name, att_date)).fetchone()
    if lock:
        return jsonify({"error": f"LOCKED! Attendance for {class_name} on {att_date} was already marked by {lock['locked_by']}."}), 403

    try:
        for e in entries:
            st = e.get("status") if e.get("status") in ("Present", "Absent", "Leave") else "Present"
            db.execute("INSERT INTO attendance (student_id, class_name, att_date, status, marked_by) VALUES (?, ?, ?, ?, ?)", (e["student_id"], class_name, att_date, st, g.current_user["username"]))
        db.execute("INSERT INTO attendance_locks (class_name, att_date, locked_by) VALUES (?, ?, ?)", (class_name, att_date, g.current_user["username"]))
        db.commit()
        return jsonify({"message": f"Attendance for {class_name} ({att_date}) marked and permanently locked."}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Attendance already exists and is locked."}), 403


# --- RESULTS (10 COLUMNS + AUTO WHATSAPP) ---
@app.route("/api/results", methods=["GET", "POST"])
@login_required()
def api_results():
    db = get_db()
    user = g.current_user

    if request.method == "GET":
        query = """SELECT r.*, s.roll_no, s.full_name, s.class_name, s.parent_whatsapp
                   FROM results r JOIN students s ON s.id = r.student_id WHERE 1=1"""
        params = []
        if user["role"] == "student":
            query += " AND r.student_id = ?"
            params.append(user["student_id"])
        query += " ORDER BY r.id DESC"
        rows = [dict(r) for r in db.execute(query, params).fetchall()]
        logs = [dict(l) for l in db.execute("SELECT w.*, s.roll_no, s.full_name FROM whatsapp_logs w LEFT JOIN students s ON s.id = w.student_id ORDER BY w.id DESC LIMIT 20").fetchall()] if user["role"] != "student" else []
        return jsonify({"results": rows, "whatsapp_logs": logs})

    if user["role"] not in ("clerk", "super_admin"):
        return jsonify({"error": "Access Denied: Only Clerk can enter results."}), 403

    data = request.get_json() or {}
    student = db.execute("SELECT * FROM students WHERE id = ?", (data.get("student_id"),)).fetchone()
    if not student:
        return jsonify({"error": "Student not found."}), 404

    exam_title = (data.get("exam_title") or "Term Assessment").strip()
    subjects = data.get("subjects") or []
    cols = []
    grand_total = 0.0
    grand_obt = 0.0
    for i in range(10):
        if i < len(subjects) and (subjects[i].get("name") or "").strip():
            s_tot = float(subjects[i].get("total") or 0)
            s_obt = float(subjects[i].get("obtained") or 0)
            grand_total += s_tot
            grand_obt += s_obt
            cols.extend([subjects[i]["name"].strip(), s_tot, s_obt])
        else:
            cols.extend(["", 0.0, 0.0])

    if grand_total <= 0:
        return jsonify({"error": "Enter at least one subject with Total Marks > 0."}), 400

    pct = round((grand_obt / grand_total) * 100, 1)
    grade = calc_grade(pct)

    settings = db.execute("SELECT college_name, whatsapp_api_url, whatsapp_api_token FROM settings WHERE id = 1").fetchone()
    parent_phone = (student["parent_whatsapp"] or student["phone"]).replace("+", "").replace("-", "").replace(" ", "")
    if parent_phone.startswith("03"):
        parent_phone = "92" + parent_phone[1:]

    msg = (
        f"Assalam-o-Alaikum! {settings['college_name']} Progress Alert:\n"
        f"Student: {student['full_name']} (Roll: {student['roll_no']}, Class: {student['class_name']})\n"
        f"Exam: {exam_title}\n"
        f"Score: {int(grand_obt)}/{int(grand_total)} ({pct}% - Grade {grade})."
    )
    wa_link = f"https://wa.me/{parent_phone}?text={urllib.parse.quote(msg)}"
    delivery_mode, wa_status = "Instant Link Ready", "Sent (Demo Ready)"

    if settings["whatsapp_api_url"] and settings["whatsapp_api_token"]:
        try:
            resp = requests.post(
                settings["whatsapp_api_url"],
                headers={"Authorization": f"Bearer {settings['whatsapp_api_token']}", "Content-Type": "application/json"},
                json={"messaging_product": "whatsapp", "to": parent_phone, "type": "text", "text": {"body": msg}},
                timeout=5,
            )
            delivery_mode = "WhatsApp Cloud API"
            wa_status = "Delivered via API" if resp.ok else f"API HTTP {resp.status_code} (Fallback Link)"
        except Exception:
            wa_status = "Fallback Link Ready"

    cur = db.cursor()
    cur.execute(
        """INSERT INTO results (
            student_id, exam_title,
            sub1_name, sub1_total, sub1_obt, sub2_name, sub2_total, sub2_obt,
            sub3_name, sub3_total, sub3_obt, sub4_name, sub4_total, sub4_obt,
            sub5_name, sub5_total, sub5_obt, sub6_name, sub6_total, sub6_obt,
            sub7_name, sub7_total, sub7_obt, sub8_name, sub8_total, sub8_obt,
            sub9_name, sub9_total, sub9_obt, sub10_name, sub10_total, sub10_obt,
            grand_total, grand_obtained, percentage, grade, whatsapp_status, whatsapp_link, entered_by
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [student["id"], exam_title] + cols + [grand_total, grand_obt, pct, grade, wa_status, wa_link, user["username"]],
    )
    cur.execute(
        "INSERT INTO whatsapp_logs (student_id, parent_phone, message_text, wa_link, delivery_mode, status) VALUES (?, ?, ?, ?, ?, ?)",
        (student["id"], parent_phone, msg, wa_link, delivery_mode, wa_status),
    )
    db.commit()
    return jsonify({"message": "Result saved & Parent WhatsApp prepared!", "percentage": pct, "grade": grade, "whatsapp_link": wa_link, "whatsapp_status": wa_status}), 201


# --- TESTS & EVENTS ---
@app.route("/api/tests", methods=["GET", "POST"])
@login_required()
def api_tests():
    db = get_db()
    user = g.current_user
    if request.method == "GET":
        return jsonify([dict(r) for r in db.execute("SELECT * FROM test_schedules ORDER BY test_date ASC, start_time ASC").fetchall()])
    if user["role"] not in ("clerk", "super_admin"):
        return jsonify({"error": "Access Denied: Only Clerk can modify Test Schedules."}), 403

    data = request.get_json() or {}
    for req in ["class_name", "subject", "syllabus", "test_date", "start_time", "end_time"]:
        if not (data.get(req) or "").strip():
            return jsonify({"error": f"Field '{req}' is required."}), 400

    db.execute(
        "INSERT INTO test_schedules (class_name, subject, syllabus, test_date, start_time, end_time, room_no, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (data["class_name"].strip(), data["subject"].strip(), data["syllabus"].strip(), data["test_date"].strip(), data["start_time"].strip(), data["end_time"].strip(), (data.get("room_no") or "Exam Hall 1").strip(), user["username"]),
    )
    db.commit()
    return jsonify({"message": "Test schedule published successfully."}), 201


@app.route("/api/tests/<int:test_id>", methods=["DELETE"])
@login_required(["clerk", "super_admin"])
def api_delete_test(test_id):
    db = get_db()
    db.execute("DELETE FROM test_schedules WHERE id = ?", (test_id,))
    db.commit()
    return jsonify({"message": "Test deleted."})


@app.route("/api/events", methods=["GET", "POST"])
@login_required()
def api_events():
    db = get_db()
    user = g.current_user
    if request.method == "GET":
        return jsonify([dict(r) for r in db.execute("SELECT * FROM events ORDER BY event_date ASC").fetchall()])
    if user["role"] not in ("clerk", "super_admin"):
        return jsonify({"error": "Access Denied: Only Clerk can post events."}), 403

    data = request.get_json() or {}
    if not data.get("title") or not data.get("event_date") or not data.get("description"):
        return jsonify({"error": "Title, date, and description are required."}), 400
    db.execute(
        "INSERT INTO events (title, event_date, event_time, venue, description, created_by) VALUES (?, ?, ?, ?, ?, ?)",
        (data["title"].strip(), data["event_date"].strip(), (data.get("event_time") or "10:00 AM").strip(), (data.get("venue") or "Main Auditorium").strip(), data["description"].strip(), user["username"]),
    )
    db.commit()
    return jsonify({"message": "Event published!"}), 201


@app.route("/api/events/<int:event_id>", methods=["DELETE"])
@login_required(["clerk", "super_admin"])
def api_delete_event(event_id):
    db = get_db()
    db.execute("DELETE FROM events WHERE id = ?", (event_id,))
    db.commit()
    return jsonify({"message": "Event removed."})


# --- SETTINGS (MULTI-COLLEGE NAME + LOGO URL + WATERMARK) ---
@app.route("/api/settings", methods=["GET", "PUT"])
@login_required()
def api_settings():
    db = get_db()
    user = g.current_user
    if request.method == "GET":
        row = dict(db.execute("SELECT * FROM settings WHERE id = 1").fetchone())
        if user["role"] != "super_admin":
            row["whatsapp_api_token"] = "******" if row["whatsapp_api_token"] else ""
            row["gemini_api_key"] = "******" if row["gemini_api_key"] else ""
        return jsonify(row)

    if user["role"] != "super_admin":
        return jsonify({"error": "Access Denied: Only Super Admin can change settings."}), 403

    data = request.get_json() or {}
    curr = db.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    new_name = (data.get("college_name") or curr["college_name"]).strip()
    new_logo = (data.get("college_logo_url") if data.get("college_logo_url") is not None else curr["college_logo_url"]).strip()
    new_session = (data.get("current_session") or curr["current_session"]).strip()

    db.execute(
        """UPDATE settings
           SET college_name = ?, college_logo_url = ?, current_session = ?, default_fine_percent = ?,
               whatsapp_api_url = ?, whatsapp_api_token = ?, gemini_api_key = ?, updated_at = CURRENT_TIMESTAMP
           WHERE id = 1""",
        (
            new_name, new_logo, new_session,
            float(data.get("default_fine_percent") if data.get("default_fine_percent") is not None else curr["default_fine_percent"]),
            (data.get("whatsapp_api_url") if data.get("whatsapp_api_url") is not None else curr["whatsapp_api_url"]).strip(),
            (data.get("whatsapp_api_token") if data.get("whatsapp_api_token") is not None else curr["whatsapp_api_token"]).strip(),
            (data.get("gemini_api_key") if data.get("gemini_api_key") is not None else curr["gemini_api_key"]).strip(),
        ),
    )
    db.commit()
    return jsonify({
        "message": "College branding & system settings updated everywhere!",
        "college": {"college_name": new_name, "college_logo_url": new_logo, "current_session": new_session},
    })


# --- UPGRADED CHATBOT (DEFAULTERS NAMES, FULL STUDENT RECORD, TESTS, TEACHERS) ---
@app.route("/api/chatbot", methods=["POST"])
@login_required()
def api_chatbot():
    data = request.get_json() or {}
    msg = (data.get("message") or "").strip()
    if not msg:
        return jsonify({"reply": "Please ask a question or type/speak a Roll No or Student Name."})

    lower = msg.lower()
    db = get_db()
    today_str = date.today().isoformat()
    today_day = datetime.now().strftime("%A")
    now_hhmm = datetime.now().strftime("%H:%M")

    # 1. Fee Defaulters List with Full Names & Balances
    if any(k in lower for k in ["defaulter", "unpaid", "baqi", "pending fee", "kis ki fee", "due", "fee"]):
        defaulters = db.execute(
            """SELECT s.roll_no, s.full_name, s.class_name,
                      SUM(f.total_payable) as due, SUM(f.paid_amount) as paid,
                      SUM(f.total_payable - f.paid_amount) as balance
               FROM fee_records f JOIN students s ON s.id = f.student_id
               WHERE f.status != 'paid'
               GROUP BY s.id HAVING balance > 0 ORDER BY balance DESC"""
        ).fetchall()
        tot = db.execute("SELECT COALESCE(SUM(total_payable),0) as r, COALESCE(SUM(paid_amount),0) as c FROM fee_records").fetchone()
        if not defaulters:
            return jsonify({"reply": f"Great news! There are 0 fee defaulters right now. Total Collected: Rs. {int(tot['c']):,}."})

        lines = [f"Fee Defaulters List ({len(defaulters)} Students) | Total Pending Balance: Rs. {int(tot['r']-tot['c']):,}:"]
        for d in defaulters:
            lines.append(f"• {d['full_name']} (Roll: {d['roll_no']}, {d['class_name']}) — Paid: Rs. {int(d['paid']):,}, Remaining Balance: Rs. {int(d['balance']):,}")
        return jsonify({"reply": "\n".join(lines)})

    # 2. Student Record Search (Roll No, Full Name, or First Name)
    students = db.execute("SELECT * FROM students").fetchall()
    matched_student = None
    for s in students:
        first_name = s["full_name"].lower().split()[0]
        if s["roll_no"].lower() in lower or s["full_name"].lower() in lower or (len(first_name) > 2 and first_name in lower and any(w in lower for w in ["record", "check", "student", "detail", "result", "btao", "show", "roll"]) or lower.strip() == first_name):
            matched_student = s
            break

    if matched_student:
        sid = matched_student["id"]
        att = db.execute("SELECT COUNT(*) as total, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present FROM attendance WHERE student_id = ?", (sid,)).fetchone()
        att_pct = round((att["present"] / att["total"]) * 100, 1) if att["total"] else 0.0
        fee = db.execute("SELECT COALESCE(SUM(total_payable),0) as due, COALESCE(SUM(paid_amount),0) as paid FROM fee_records WHERE student_id = ?", (sid,)).fetchone()
        bal = round(fee["due"] - fee["paid"], 2)
        res = db.execute("SELECT * FROM results WHERE student_id = ? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
        res_text = f"{res['exam_title']}: {int(res['grand_obtained'])}/{int(res['grand_total'])} ({res['percentage']}% - Grade {res['grade']})" if res else "No result uploaded yet"

        reply = (
            f"Complete Record for {matched_student['full_name']}:\n"
            f"• Roll No: {matched_student['roll_no']} | S/O: {matched_student['father_name']}\n"
            f"• Class: {matched_student['class_name']}-{matched_student['section']} (Session {matched_student['session']})\n"
            f"• Phone: {matched_student['phone']} | Parent WhatsApp: {matched_student['parent_whatsapp']}\n"
            f"• Attendance: {att_pct}% ({att['present']}/{att['total']} classes)\n"
            f"• Fee Summary: Total Rs. {int(fee['due']):,}, Paid Rs. {int(fee['paid']):,}, Balance Rs. {int(bal):,}\n"
            f"• Latest Result: {res_text}"
        )
        return jsonify({"reply": reply})

    # 3. Today's Tests & Syllabus
    if any(k in lower for k in ["test", "exam", "quiz", "syllabus", "aaj kon", "today"]):
        tests = db.execute("SELECT * FROM test_schedules WHERE test_date = ? ORDER BY start_time", (today_str,)).fetchall()
        if not tests:
            upcoming = db.execute("SELECT * FROM test_schedules WHERE test_date >= ? ORDER BY test_date LIMIT 3", (today_str,)).fetchall()
            if upcoming:
                lines = [f"No tests specifically for today ({today_str}). Upcoming tests:"]
                for t in upcoming:
                    lines.append(f"• {t['test_date']} | {t['class_name']} - {t['subject']} ({t['start_time']} - {t['end_time']}, {t['room_no']}). Syllabus: {t['syllabus']}")
                return jsonify({"reply": "\n".join(lines)})
            return jsonify({"reply": "No tests scheduled right now."})
        lines = [f"Today's Test Schedule ({today_str}):"]
        for t in tests:
            lines.append(f"• {t['class_name']} | {t['subject']} ({t['start_time']} - {t['end_time']}, {t['room_no']})\n  Syllabus: {t['syllabus']}")
        return jsonify({"reply": "\n".join(lines)})

    # 4. Teacher Location & Schedule
    teachers = db.execute("SELECT * FROM teachers").fetchall()
    matched_teacher = None
    for t in teachers:
        parts = [p for p in t["full_name"].lower().replace("prof.", "").replace("dr.", "").replace("mr.", "").replace("ms.", "").split() if len(p) > 2]
        if t["full_name"].lower() in lower or any(p in lower for p in parts):
            matched_teacher = t
            break

    if matched_teacher or any(k in lower for k in ["teacher", "professor", "room", "lecture", "timetable", "kaha"]):
        if matched_teacher:
            slots = db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? AND day_of_week = ? ORDER BY start_time", (matched_teacher["id"], today_day)).fetchall()
            lines = [f"{matched_teacher['full_name']} ({matched_teacher['department']}) - Today ({today_day}):"]
            cur_hit = False
            for sl in slots:
                tag = " [CURRENTLY HERE]" if sl["start_time"] <= now_hhmm <= sl["end_time"] else ""
                if tag: cur_hit = True
                lines.append(f"• {sl['start_time']} - {sl['end_time']}: {sl['subject']} ({sl['class_name']}) in {sl['room_no']}{tag}")
            if not cur_hit:
                lines.append(f"Note: At {now_hhmm}, professor is free / not in an active class.")
            return jsonify({"reply": "\n".join(lines)})
        return jsonify({"reply": f"Total Faculty: {len(teachers)} professors. Mention a name like 'Prof Tariq' or 'Sanaullah' to check their current room."})

    # 5. Events & Overview
    if any(k in lower for k in ["event", "notice", "program", "function"]):
        events = db.execute("SELECT * FROM events WHERE event_date >= ? ORDER BY event_date LIMIT 4", (today_str,)).fetchall()
        if not events: return jsonify({"reply": "No upcoming events posted."})
        return jsonify({"reply": "Upcoming Events:\n" + "\n".join([f"• {e['title']} on {e['event_date']} at {e['event_time']} ({e['venue']})" for e in events])})

    if any(k in lower for k in ["attendance", "student", "active", "session", "college"]):
        s = db.execute("SELECT college_name, current_session FROM settings WHERE id = 1").fetchone()
        cnt = db.execute("SELECT COUNT(*) FROM students WHERE status = 'active'").fetchone()[0]
        att = db.execute("SELECT COUNT(*) as t, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as p FROM attendance").fetchone()
        pct = round((att["p"] / att["t"]) * 100, 1) if att["t"] else 0.0
        return jsonify({"reply": f"{s['college_name']} (Session {s['current_session']}): Active Students = {cnt}, Overall Attendance = {pct}%."})

    settings = db.execute("SELECT college_name, current_session, gemini_api_key FROM settings WHERE id = 1").fetchone()
    if settings["gemini_api_key"]:
        try:
            g_resp = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={settings['gemini_api_key']}",
                json={"contents": [{"parts": [{"text": f"Assistant for {settings['college_name']} College ERP (Session {settings['current_session']}). Answer concisely: {msg}"}]}]},
                timeout=8,
            )
            if g_resp.ok:
                return jsonify({"reply": g_resp.json()["candidates"][0]["content"]["parts"][0]["text"]})
        except Exception:
            pass

    return jsonify({
        "reply": (
            "Aap mujhse pooch sakte hain:\n"
            "• 'Fee defaulters ke naam batao'\n"
            "• 'CS-101' ya 'Ayesha ka record check karo'\n"
            "• 'Aaj kaun sa test hai?'\n"
            "• 'Where is Prof Tariq?'"
        )
    })


if __name__ == "__main__":
    init_db_and_seed()
    print("College ERP Server Running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)