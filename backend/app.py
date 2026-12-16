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
if os.environ.get("VERCEL"):
    import shutil
    _local_db = os.path.join(PROJECT_ROOT, "database", "college_erp.db")
    DB_PATH = "/tmp/college_erp.db"
    if not os.path.exists(DB_PATH) and os.path.exists(_local_db):
        shutil.copy2(_local_db, DB_PATH)
else:
    DB_PATH = os.path.join(PROJECT_ROOT, "database", "college_erp.db")
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR)
app.config["SECRET_KEY"] = os.environ.get(
    "ERP_SECRET_KEY",
    "College-ERP-Development-Secret-Key-2026-Change-Before-Deployment"
)
CORS(app, resources={r"/api/*": {"origins": "*"}})

serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])

ADMIN_OFFICE_ROLES = ("super_admin", "principal", "office")

ROLE_LABELS = {
    "super_admin": "Owner",
    "office": "Admin Office",
    "principal": "Principal",
    "fee_collector": "Fee Collector",
    "clerk": "Clerk",
    "teacher": "Teacher",
    "student": "Student",
}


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


def ensure_column(cur, table, col_name, col_def):
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()]
    if col_name not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")


def init_db_and_seed():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY,
            college_name TEXT NOT NULL,
            campus_location TEXT DEFAULT 'Main Campus',
            campus_place TEXT DEFAULT 'Gulgasht Colony, Multan',
            campuses_list TEXT DEFAULT 'Main Campus, City Campus',
            contact_phone TEXT DEFAULT '042-1234567',
            bank_name TEXT DEFAULT 'Habib Bank Limited (HBL)',
            bank_account_no TEXT DEFAULT '00427901234503',
            college_logo_url TEXT DEFAULT '',
            current_session TEXT DEFAULT '2025-2026',
            default_fine_percent REAL DEFAULT 5.0,
            whatsapp_api_url TEXT DEFAULT '',
            whatsapp_api_token TEXT DEFAULT '',
            gemini_api_key TEXT DEFAULT '',
            teacher_lock_attendance INTEGER DEFAULT 1,
            collector_fees_only INTEGER DEFAULT 1,
            clerk_restrict_students INTEGER DEFAULT 1,
            student_read_only INTEGER DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            student_id INTEGER,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            father_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            section TEXT DEFAULT 'A',
            session TEXT NOT NULL,
            phone TEXT NOT NULL,
            parent_whatsapp TEXT NOT NULL,
            student_whatsapp TEXT DEFAULT '',
            email TEXT,
            address TEXT,
            admission_date TEXT NOT NULL,
            tuition_fee REAL NOT NULL,
            other_charges_label TEXT DEFAULT 'Other Charges',
            other_charges REAL DEFAULT 0.0,
            portal_username TEXT DEFAULT '',
            portal_password TEXT DEFAULT 'student123',
            photo_url TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS fee_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            month_title TEXT NOT NULL,
            tuition_amount REAL NOT NULL,
            other_charges REAL DEFAULT 0.0,
            other_charges_note TEXT DEFAULT '',
            fine_enabled INTEGER DEFAULT 0,
            fine_percent REAL DEFAULT 0.0,
            fine_amount REAL DEFAULT 0.0,
            fine_reason TEXT DEFAULT '',
            total_payable REAL NOT NULL,
            paid_amount REAL DEFAULT 0.0,
            status TEXT DEFAULT 'unpaid',
            due_date TEXT,
            paid_date TEXT,
            receipt_no TEXT DEFAULT '',
            collected_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS fee_payments_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fee_record_id INTEGER NOT NULL REFERENCES fee_records(id) ON DELETE CASCADE,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            amount_paid REAL NOT NULL,
            payment_date TEXT NOT NULL,
            receipt_no TEXT NOT NULL,
            collected_by TEXT DEFAULT '',
            note TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emp_code TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            qualification TEXT NOT NULL,
            department TEXT NOT NULL,
            main_subject TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            address TEXT DEFAULT '',
            joining_date TEXT,
            salary REAL DEFAULT 0.0,
            bio TEXT,
            photo_url TEXT DEFAULT '',
            password_hash TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS teacher_timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL REFERENCES teachers(id) ON DELETE CASCADE,
            day_of_week TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_name TEXT NOT NULL,
            room_no TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            class_name TEXT NOT NULL,
            att_date TEXT NOT NULL,
            status TEXT NOT NULL,
            marked_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, att_date)
        );

        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            exam_title TEXT NOT NULL,
            sub1_name TEXT DEFAULT '', sub1_total REAL DEFAULT 0, sub1_obt REAL DEFAULT 0,
            sub2_name TEXT DEFAULT '', sub2_total REAL DEFAULT 0, sub2_obt REAL DEFAULT 0,
            sub3_name TEXT DEFAULT '', sub3_total REAL DEFAULT 0, sub3_obt REAL DEFAULT 0,
            sub4_name TEXT DEFAULT '', sub4_total REAL DEFAULT 0, sub4_obt REAL DEFAULT 0,
            sub5_name TEXT DEFAULT '', sub5_total REAL DEFAULT 0, sub5_obt REAL DEFAULT 0,
            sub6_name TEXT DEFAULT '', sub6_total REAL DEFAULT 0, sub6_obt REAL DEFAULT 0,
            sub7_name TEXT DEFAULT '', sub7_total REAL DEFAULT 0, sub7_obt REAL DEFAULT 0,
            sub8_name TEXT DEFAULT '', sub8_total REAL DEFAULT 0, sub8_obt REAL DEFAULT 0,
            sub9_name TEXT DEFAULT '', sub9_total REAL DEFAULT 0, sub9_obt REAL DEFAULT 0,
            sub10_name TEXT DEFAULT '', sub10_total REAL DEFAULT 0, sub10_obt REAL DEFAULT 0,
            grand_total REAL NOT NULL,
            grand_obtained REAL NOT NULL,
            percentage REAL NOT NULL,
            grade TEXT NOT NULL,
            whatsapp_status TEXT DEFAULT '',
            whatsapp_link TEXT DEFAULT '',
            entered_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS test_schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_name TEXT NOT NULL,
            subject TEXT NOT NULL,
            syllabus TEXT NOT NULL,
            test_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            room_no TEXT NOT NULL,
            created_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_date TEXT NOT NULL,
            event_time TEXT NOT NULL,
            venue TEXT NOT NULL,
            description TEXT NOT NULL,
            created_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    for col, cdef in [
        ("campus_location", "TEXT DEFAULT 'Main Campus'"),
        ("campus_place", "TEXT DEFAULT 'Gulgasht Colony, Multan'"),
        ("campuses_list", "TEXT DEFAULT 'Main Campus, City Campus'"),
        ("contact_phone", "TEXT DEFAULT '0300-1234567'"),
        ("bank_name", "TEXT DEFAULT 'Habib Bank Limited (HBL)'"),
        ("bank_account_no", "TEXT DEFAULT '00427901234503'"),
        ("college_logo_url", "TEXT DEFAULT ''"),
        ("current_session", "TEXT DEFAULT '2025-2026'"),
        ("default_fine_percent", "REAL DEFAULT 5.0"),
        ("whatsapp_api_url", "TEXT DEFAULT ''"),
        ("whatsapp_api_token", "TEXT DEFAULT ''"),
        ("gemini_api_key", "TEXT DEFAULT ''"),
        ("teacher_lock_attendance", "INTEGER DEFAULT 1"),
        ("collector_fees_only", "INTEGER DEFAULT 1"),
        ("clerk_restrict_students", "INTEGER DEFAULT 1"),
        ("student_read_only", "INTEGER DEFAULT 1"),
    ]:
        ensure_column(cur, "settings", col, cdef)

    for col, cdef in [
        ("student_whatsapp", "TEXT DEFAULT ''"),
        ("portal_username", "TEXT DEFAULT ''"),
        ("portal_password", "TEXT DEFAULT 'student123'"),
        ("photo_url", "TEXT DEFAULT ''"),
    ]:
        ensure_column(cur, "students", col, cdef)

    for col, cdef in [
        ("photo_url", "TEXT DEFAULT ''"),
        ("password_hash", "TEXT DEFAULT ''"),
    ]:
        ensure_column(cur, "teachers", col, cdef)

    cur.execute("""
        INSERT OR IGNORE INTO settings (id, college_name, campus_location, campus_place, campuses_list, contact_phone, bank_name, bank_account_no, college_logo_url, current_session, default_fine_percent, teacher_lock_attendance, collector_fees_only, clerk_restrict_students, student_read_only)
        VALUES (1, 'Punjab College of Sciences', 'Main Campus', 'Gulgasht Colony, Multan', 'Main Campus (Gulgasht), City Campus (Bosan Road)', '0300-1234567', 'Habib Bank Limited (HBL)', '00427901234503', 'https://cdn-icons-png.flaticon.com/512/2997/2997295.png', '2025-2026', 5.0, 1, 1, 1, 1)
    """)

    users_seed = [
        ("admin", "College Owner", "owner@college.edu", generate_password_hash("admin123"), "super_admin", None),
        ("office", "Admin Office", "office@college.edu", generate_password_hash("office123"), "office", None),
        ("principal", "College Principal", "principal@college.edu", generate_password_hash("prin123"), "principal", None),
        ("collector", "Fee Collector", "collector@college.edu", generate_password_hash("fee123"), "fee_collector", None),
        ("clerk", "Academic Clerk", "clerk@college.edu", generate_password_hash("clerk123"), "clerk", None),
        ("teacher", "Faculty Teacher", "teacher@college.edu", generate_password_hash("teacher123"), "teacher", None),
        ("TCH-01", "Faculty Teacher 01", "teacher1@college.edu", generate_password_hash("teacher123"), "teacher", None),
    ]
    for u in users_seed:
        cur.execute("INSERT OR IGNORE INTO users (username, full_name, email, password_hash, role, student_id) VALUES (?, ?, ?, ?, ?, ?)", u)

    for uname, clean_label in [
        ("admin", "College Owner"),
        ("office", "Admin Office"),
        ("principal", "College Principal"),
        ("collector", "Fee Collector"),
        ("clerk", "Academic Clerk"),
        ("teacher", "Faculty Teacher"),
        ("TCH-01", "Faculty Teacher 01"),
    ]:
        cur.execute("UPDATE users SET full_name = ? WHERE username = ? AND full_name IN ('System Administrator (Owner)', 'Admin Office Manager', 'Prof. Dr. Imran Javaid (Principal)', 'Kamran Siddiqui (Fee Collector)', 'Kamran Siddiqui (Fee & Admission)', 'Sajid Mehmood (Clerk)', 'Sajid Mehmood (Exams & Schedules)', 'Prof. Dr. Tariq Jamil')", (clean_label, uname))

    student_count = cur.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if student_count == 0:
        today = date.today()
        today_str = today.isoformat()
        yesterday_str = (today - timedelta(days=1)).isoformat()

        avatars = [
            "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1438761681033-6461ffad8d80?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1517841905240-472988babdf9?w=150&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?w=150&auto=format&fit=crop&q=80"
        ]

        raw_students = [
            ("MED-24-01", "Ayesha Bibi", "Tariq Mahmood", "11th FSc Pre-Medical", "A", 80000, 2500, "paid", avatars[0]),
            ("MED-24-02", "Zainab Fatima", "Shahid Latif", "11th FSc Pre-Medical", "A", 80000, 2500, "paid", avatars[2]),
            ("MED-24-03", "Muhammad Bilal", "Muhammad Aslam", "11th FSc Pre-Medical", "A", 85000, 2500, "paid", avatars[1]),
            ("MED-24-04", "Usman Ghani", "Ghani Ur Rehman", "11th FSc Pre-Medical", "A", 80000, 2500, "partial", avatars[3]),
            ("MED-24-05", "Hamza Tariq", "Tariq Jameel", "11th FSc Pre-Medical", "A", 80000, 2500, "unpaid", avatars[5]),
            ("ENG-24-01", "Ali Raza", "Raza Muhammad", "11th FSc Pre-Engineering", "A", 75000, 2000, "paid", avatars[7]),
            ("ENG-24-02", "Saad Sheikh", "Sheikh Imtiaz", "11th FSc Pre-Engineering", "A", 75000, 2000, "paid", avatars[9]),
            ("ENG-24-03", "Abdullah Shahid", "Shahid Nazir", "11th FSc Pre-Engineering", "A", 80000, 2000, "partial", avatars[1]),
            ("ENG-24-04", "Omer Farooq", "Farooq Ahmad", "11th FSc Pre-Engineering", "A", 75000, 2000, "unpaid", avatars[3]),
            ("ENG-24-05", "Danish Ali", "Ali Muhammad", "11th FSc Pre-Engineering", "A", 75000, 2000, "unpaid", avatars[5]),
            ("ICS-24-01", "Muhammad Ali", "Muhammad Tariq", "11th ICS (Computer)", "A", 95000, 3000, "paid", avatars[7]),
            ("ICS-24-02", "Talha Haroon", "Haroon Rasheed", "11th ICS (Computer)", "A", 95000, 3000, "paid", avatars[9]),
            ("ICS-24-03", "Shahzaib Khan", "Kamran Khan", "11th ICS (Computer)", "A", 90000, 3000, "partial", avatars[1]),
            ("ICS-24-04", "Arslan Rauf", "Abdul Rauf", "11th ICS (Computer)", "A", 95000, 3000, "partial", avatars[3]),
            ("ICS-24-05", "Babar Azam", "Azam Siddiqui", "11th ICS (Computer)", "A", 95000, 3000, "unpaid", avatars[5]),
            ("MED-25-01", "Fatima Noor", "Noor Muhammad", "12th FSc Pre-Medical", "A", 90000, 2500, "paid", avatars[4]),
            ("MED-25-02", "Hassan Raza", "Raza Ullah", "12th FSc Pre-Medical", "A", 90000, 2500, "paid", avatars[7]),
            ("MED-25-03", "Mustafa Kamal", "Kamal Uddin", "12th FSc Pre-Medical", "A", 95000, 2500, "partial", avatars[9]),
            ("MED-25-04", "Zubair Ahmad", "Bashir Ahmad", "12th FSc Pre-Medical", "A", 90000, 2500, "unpaid", avatars[1]),
            ("MED-25-05", "Waqas Younas", "Younas Ali", "12th FSc Pre-Medical", "A", 90000, 2500, "unpaid", avatars[3]),
            ("BSCS-S1-01", "Zeeshan Haider", "Haider Abbas", "BS Computer Science (Sem-1)", "M", 120000, 5000, "paid", avatars[5]),
            ("BSCS-S1-02", "Noman Bashir", "Bashir Hussain", "BS Computer Science (Sem-1)", "M", 120000, 5000, "partial", avatars[7]),
            ("BSCS-S1-03", "Sarmad Sultan", "Sultan Mahmood", "BS Computer Science (Sem-1)", "M", 120000, 5000, "unpaid", avatars[9]),
            ("DPT-S2-01", "Kashif Munir", "Munir Ahmad", "Medical DPT (Sem-2)", "M", 150000, 6000, "paid", avatars[1]),
            ("DPT-S2-02", "Areeba Shakeel", "Shakeel Akhtar", "Medical DPT (Sem-2)", "M", 150000, 6000, "partial", avatars[6]),
        ]

        for idx, (roll, name, father, cls, sec, t_fee, o_fee, st, photo) in enumerate(raw_students, start=1):
            phone = f"0300{str(idx).zfill(7)}"
            cur.execute("""
                INSERT INTO students (roll_no, full_name, father_name, class_name, section, session, phone, parent_whatsapp, student_whatsapp, email, address, admission_date, tuition_fee, other_charges_label, other_charges, portal_username, portal_password, photo_url, status)
                VALUES (?, ?, ?, ?, ?, '2025-2026', ?, ?, ?, ?, 'Gulgasht Colony, Multan', ?, ?, 'Lab & Registration', ?, ?, 'student123', ?, 'active')
            """, (roll, name, father, cls, sec, phone, f"92{phone[1:]}", f"92{phone[1:]}", f"{roll.lower()}@college.edu", today_str, t_fee, o_fee, roll, photo))
            sid = cur.lastrowid

            cur.execute("INSERT OR IGNORE INTO users (username, full_name, email, password_hash, role, student_id) VALUES (?, ?, ?, ?, 'student', ?)",
                        (roll, f"Student ({roll})", f"{roll.lower()}@college.edu", generate_password_hash("student123"), sid))

            total_payable = t_fee + o_fee
            paid_amt = total_payable if st == "paid" else (round(total_payable * 0.4, 2) if st == "partial" else 0.0)
            rcp = f"RCP-2026-{sid}" if paid_amt > 0 else ""
            fine_on = 1 if st == "unpaid" else 0
            fine_amt = round(total_payable * 0.05, 2) if fine_on else 0.0

            cur.execute("""
                INSERT INTO fee_records (student_id, month_title, tuition_amount, other_charges, other_charges_note, fine_enabled, fine_percent, fine_amount, fine_reason, total_payable, paid_amount, status, due_date, paid_date, receipt_no, collected_by)
                VALUES (?, 'Annual Course Fee', ?, ?, 'Lab & Admin', ?, 5.0, ?, 'Late Fee', ?, ?, ?, ?, ?, ?, 'Fee Collector')
            """, (sid, t_fee, o_fee, fine_on, fine_amt, total_payable + fine_amt, paid_amt, st, today_str, today_str if paid_amt > 0 else None, rcp))
            fid = cur.lastrowid

            if paid_amt > 0:
                cur.execute("INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, 'Fee Collector', 'Installment Deposit')",
                            (fid, sid, paid_amt, today_str, rcp))

            att_status = "Absent" if idx in (5, 9, 15, 20) else ("Leave" if idx in (10, 23) else "Present")
            cur.execute("INSERT INTO attendance (student_id, class_name, att_date, status, marked_by) VALUES (?, ?, ?, ?, 'Teacher')",
                        (sid, cls, yesterday_str, att_status))

        p_hash_t = generate_password_hash("teacher123")
        teachers_data = [
            ("TCH-01", "Faculty Teacher 01", "PhD Computer Science", "Computer Science", "Artificial Intelligence & Python", "0300-0000001", "teacher1@college.edu", "Main Campus Staff Block", "2020-02-15", 115000, "Department Faculty Member", "https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=150&auto=format&fit=crop&q=80", p_hash_t),
            ("TCH-02", "Faculty Teacher 02", "M.Phil Physics", "Science", "Applied Physics", "0300-0000002", "teacher2@college.edu", "Main Campus Staff Block", "2021-08-10", 85000, "Physics Faculty Member", "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&auto=format&fit=crop&q=80", p_hash_t),
            ("TCH-03", "Faculty Teacher 03", "MS Mathematics", "Mathematics", "Calculus & Algebra", "0300-0000003", "teacher3@college.edu", "Main Campus Staff Block", "2022-01-05", 78000, "Mathematics Faculty Member", "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80", p_hash_t),
            ("TCH-04", "Faculty Teacher 04", "MS Software Engineering", "Computer Science", "Database Systems & Web", "0300-0000004", "teacher4@college.edu", "Main Campus Staff Block", "2023-03-12", 82000, "Software Engineering Faculty Member", "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80", p_hash_t)
        ]
        for td in teachers_data:
            cur.execute("""
                INSERT OR IGNORE INTO teachers (emp_code, full_name, qualification, department, main_subject, phone, email, address, joining_date, salary, bio, photo_url, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, td)
            tid = cur.lastrowid
            if tid:
                cur.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, 'teacher')",
                            (td[0], td[1], td[6], td[12]))
                for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]:
                    cur.execute("INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, '08:30', '09:30', ?, '11th ICS (Computer)', 'Room 101')",
                                (tid, d, td[4]))
                    cur.execute("INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, '10:00', '11:00', ?, '11th FSc Pre-Medical', 'Room 204')",
                                (tid, d, td[4]))

        cur.executemany("""
            INSERT INTO events (title, event_date, event_time, venue, description, created_by)
            VALUES (?, ?, ?, ?, ?, 'clerk')
        """, [
            ("Annual Sports Gala 2026", (today + timedelta(days=5)).isoformat(), "09:00 AM", "College Sports Ground", "Inter-class cricket, football and athletics competitions."),
            ("AI & Science Project Expo", (today + timedelta(days=12)).isoformat(), "10:30 AM", "Main Auditorium", "Students presenting robotics and software engineering projects."),
            ("Parent-Teacher Progress Meeting", (today + timedelta(days=18)).isoformat(), "09:30 AM", "Campus Lawn", "Term results review and fee clearance discussions.")
        ])

        cur.executemany("""
            INSERT INTO test_schedules (class_name, subject, syllabus, test_date, start_time, end_time, room_no, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'clerk')
        """, [
            ("11th FSc Pre-Medical", "Biology", "Chapter 1 & 2: Cell Structure & Enzymes (Complete)", today_str, "09:00 AM", "10:30 AM", "Room 101"),
            ("11th ICS (Computer)", "Computer Science", "Chapter 1 to 3: Python Fundamentals & Logic", (today + timedelta(days=2)).isoformat(), "10:00 AM", "11:30 AM", "Lab 02"),
            ("11th FSc Pre-Engineering", "Physics", "Chapter 2 & 3: Vectors, Equilibrium & Motion", (today + timedelta(days=4)).isoformat(), "09:00 AM", "10:30 AM", "Room 202"),
            ("12th FSc Pre-Medical", "Chemistry", "Organic Chemistry Chapter 7 & 8", (today + timedelta(days=6)).isoformat(), "11:00 AM", "12:30 PM", "Room 105"),
        ])

        sample_results = [
            (1, "Mid-Term Assessment 2026", "English", 100, 88, "Urdu", 100, 82, "Islamiat", 50, 45, "Physics", 85, 76, "Chemistry", 85, 78, "Biology", 85, 80, "Maths", 100, 91, "Computer", 75, 68, "", 0, 0, "", 0, 0, 680, 608, 89.4, "A+"),
            (2, "Mid-Term Assessment 2026", "English", 100, 84, "Urdu", 100, 79, "Islamiat", 50, 44, "Physics", 85, 71, "Chemistry", 85, 75, "Biology", 85, 79, "", 0, 0, "", 0, 0, "", 0, 0, "", 0, 0, 505, 432, 85.5, "A+"),
            (6, "Mid-Term Assessment 2026", "English", 100, 75, "Urdu", 100, 74, "Islamiat", 50, 40, "Physics", 85, 70, "Chemistry", 85, 69, "Maths", 100, 82, "", 0, 0, "", 0, 0, "", 0, 0, "", 0, 0, 520, 410, 78.8, "A"),
            (11, "Mid-Term Assessment 2026", "English", 100, 81, "Urdu", 100, 77, "Islamiat", 50, 43, "Physics", 85, 73, "Maths", 100, 86, "Computer", 75, 70, "", 0, 0, "", 0, 0, "", 0, 0, "", 0, 0, 510, 430, 84.3, "A"),
        ]
        for sr in sample_results:
            cur.execute("""
                INSERT INTO results (
                    student_id, exam_title,
                    sub1_name, sub1_total, sub1_obt, sub2_name, sub2_total, sub2_obt,
                    sub3_name, sub3_total, sub3_obt, sub4_name, sub4_total, sub4_obt,
                    sub5_name, sub5_total, sub5_obt, sub6_name, sub6_total, sub6_obt,
                    sub7_name, sub7_total, sub7_obt, sub8_name, sub8_total, sub8_obt,
                    sub9_name, sub9_total, sub9_obt, sub10_name, sub10_total, sub10_obt,
                    grand_total, grand_obtained, percentage, grade, whatsapp_status, whatsapp_link, entered_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Ready', '', 'clerk')
            """, sr)

    conn.commit()
    conn.close()


def format_wa_phone(raw_phone):
    p = "".join(ch for ch in (raw_phone or "") if ch.isdigit())
    if p.startswith("03"):
        p = "92" + p[1:]
    return p


def try_auto_whatsapp_api(db, phone, message):
    row = db.execute("SELECT whatsapp_api_url, whatsapp_api_token FROM settings WHERE id = 1").fetchone()
    if not row or not (row["whatsapp_api_url"] or "").strip():
        return False
    try:
        headers = {"Content-Type": "application/json"}
        if (row["whatsapp_api_token"] or "").strip():
            headers["Authorization"] = f"Bearer {row['whatsapp_api_token'].strip()}"
        r = requests.post(row["whatsapp_api_url"].strip(), json={"phone": phone, "message": message}, headers=headers, timeout=5)
        return r.ok
    except Exception:
        return False


def get_security_policy(db):
    row = db.execute(
        "SELECT teacher_lock_attendance, collector_fees_only, clerk_restrict_students, student_read_only FROM settings WHERE id = 1"
    ).fetchone()
    if not row:
        return {
            "teacher_lock_attendance": True,
            "collector_fees_only": True,
            "clerk_restrict_students": True,
            "student_read_only": True,
        }
    return {
        "teacher_lock_attendance": bool(row["teacher_lock_attendance"]),
        "collector_fees_only": bool(row["collector_fees_only"]),
        "clerk_restrict_students": bool(row["clerk_restrict_students"]),
        "student_read_only": bool(row["student_read_only"]),
    }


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
            u_dict = dict(user)
            if u_dict["role"] == "teacher":
                t_row = db.execute("SELECT id FROM teachers WHERE LOWER(emp_code) = LOWER(?)", (u_dict["username"],)).fetchone()
                u_dict["teacher_id"] = t_row["id"] if t_row else None
            return u_dict
    except (BadSignature, SignatureExpired):
        return None
    return None


def login_required(roles=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required or account suspended. Please login."}), 401
            if roles and user["role"] not in roles:
                return jsonify({"error": f"Security Access Denied: Role ({user['role']}) cannot perform this action."}), 403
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


def get_public_settings(db):
    row = db.execute(
        "SELECT college_name, campus_location, campus_place, campuses_list, contact_phone, bank_name, bank_account_no, college_logo_url, current_session, default_fine_percent FROM settings WHERE id = 1"
    ).fetchone()
    return dict(row)


@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api/branding", methods=["GET"])
def api_branding():
    db = get_db()
    return jsonify(get_public_settings(db))


# ==================== 1. LOGIN API ====================
@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "Username/Roll No and Password are required."}), 400

    db = get_db()
    cur = db.cursor()

    existing_u = cur.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()
    if existing_u and existing_u["is_active"] == 0:
        return jsonify({"error": "Your account has been suspended by Security Admin."}), 403

    user = cur.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?) AND is_active = 1", (username,)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        token = serializer.dumps({"user_id": user["id"], "role": user["role"]})
        settings = get_public_settings(db)
        teacher_id = None
        if user["role"] == "teacher":
            t_row = db.execute("SELECT id FROM teachers WHERE LOWER(emp_code) = LOWER(?)", (user["username"],)).fetchone()
            teacher_id = t_row["id"] if t_row else None

        return jsonify({
            "token": token,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "full_name": user["full_name"],
                "email": user["email"],
                "role": user["role"],
                "student_id": user["student_id"],
                "teacher_id": teacher_id
            },
            "college": settings,
            "security": get_security_policy(db)
        })

    st = cur.execute("SELECT * FROM students WHERE LOWER(roll_no) = LOWER(?) OR LOWER(portal_username) = LOWER(?)", (username, username)).fetchone()
    if st:
        expected_pass = st["portal_password"] or "student123"
        if password == expected_pass:
            p_hash = generate_password_hash(expected_pass)
            cur.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role, student_id) VALUES (?, ?, ?, ?, 'student', ?)",
                        (st["portal_username"] or st["roll_no"], st["full_name"], st["email"], p_hash, st["id"]))
            db.commit()
            user_row = cur.execute("SELECT * FROM users WHERE student_id = ?", (st["id"],)).fetchone()
            token = serializer.dumps({"user_id": user_row["id"], "role": "student"})
            return jsonify({
                "token": token,
                "user": {
                    "id": user_row["id"],
                    "username": st["portal_username"] or st["roll_no"],
                    "full_name": st["full_name"],
                    "email": st["email"],
                    "role": "student",
                    "student_id": st["id"],
                    "class_name": st["class_name"]
                },
                "college": get_public_settings(db),
                "security": get_security_policy(db)
            })

    tch = cur.execute("SELECT * FROM teachers WHERE LOWER(emp_code) = LOWER(?)", (username,)).fetchone()
    if tch:
        if (tch["password_hash"] and check_password_hash(tch["password_hash"], password)) or (not tch["password_hash"] and password == "teacher123"):
            p_hash = generate_password_hash(password)
            cur.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, 'teacher')",
                        (tch["emp_code"], tch["full_name"], tch["email"], p_hash))
            db.commit()
            u_row = cur.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (tch["emp_code"],)).fetchone()
            token = serializer.dumps({"user_id": u_row["id"], "role": "teacher"})
            return jsonify({
                "token": token,
                "user": {
                    "id": u_row["id"],
                    "username": tch["emp_code"],
                    "full_name": tch["full_name"],
                    "email": tch["email"],
                    "role": "teacher",
                    "teacher_id": tch["id"]
                },
                "college": get_public_settings(db),
                "security": get_security_policy(db)
            })

    return jsonify({"error": "Invalid Username or Password! Check your login credentials."}), 401


@app.route("/api/auth/me", methods=["GET"])
@login_required()
def api_me():
    db = get_db()
    return jsonify({"user": g.current_user, "college": get_public_settings(db), "security": get_security_policy(db)})


# ==================== 2. DASHBOARD & STUDENT PORTAL ====================
@app.route("/api/dashboard", methods=["GET"])
@login_required(["super_admin", "principal", "office", "teacher", "fee_collector"])
def api_dashboard():
    db = get_db()
    user = g.current_user
    settings = get_public_settings(db)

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
        """SELECT s.id, s.roll_no, s.full_name, s.father_name, s.class_name, s.parent_whatsapp, s.student_whatsapp, s.phone, s.photo_url,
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

    recent_students_rows = db.execute(
        """SELECT s.id, s.roll_no, s.full_name, s.father_name, s.class_name, s.section, s.photo_url, s.phone, s.parent_whatsapp,
                  COALESCE(SUM(f.total_payable),0) as total_due,
                  COALESCE(SUM(f.paid_amount),0) as total_paid,
                  CASE
                    WHEN COALESCE(SUM(f.total_payable - f.paid_amount),0) <= 0 THEN 'paid'
                    WHEN COALESCE(SUM(f.paid_amount),0) > 0 THEN 'partial'
                    ELSE 'unpaid'
                  END as fee_status
           FROM students s
           LEFT JOIN fee_records f ON f.student_id = s.id
           WHERE s.status = 'active'
           GROUP BY s.id
           ORDER BY s.id DESC LIMIT 12"""
    ).fetchall()
    recent_students = [dict(r) for r in recent_students_rows]

    today_dt = date.today()
    today_str = today_dt.isoformat()
    week_end_str = (today_dt + timedelta(days=7)).isoformat()
    todays_tests = [dict(r) for r in db.execute(
        "SELECT * FROM test_schedules WHERE test_date >= ? ORDER BY test_date ASC, start_time ASC",
        (today_str,)
    ).fetchall()]
    weekly_tests = [dict(r) for r in db.execute(
        "SELECT * FROM test_schedules WHERE test_date >= ? AND test_date <= ? ORDER BY test_date ASC, start_time ASC",
        (today_str, week_end_str)
    ).fetchall()]
    upcoming_events = [dict(r) for r in db.execute(
        "SELECT * FROM events ORDER BY event_date ASC"
    ).fetchall()]
    class_strength = [dict(r) for r in db.execute("SELECT class_name, COUNT(*) as count FROM students WHERE status = 'active' GROUP BY class_name").fetchall()]

    return jsonify({
        "college_name": settings["college_name"],
        "campus_location": settings["campus_location"],
        "campus_place": settings["campus_place"],
        "campuses_list": settings["campuses_list"],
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
        "recent_students": recent_students,
        "todays_tests": todays_tests,
        "weekly_tests": weekly_tests,
        "upcoming_events": upcoming_events,
        "class_strength": class_strength,
        "viewer_role": user["role"],
    })


@app.route("/api/student-portal", methods=["GET"])
@login_required(["student"])
def api_student_portal():
    db = get_db()
    sid = g.current_user.get("student_id")
    student = db.execute("SELECT * FROM students WHERE id = ?", (sid,)).fetchone()
    if not student:
        return jsonify({"error": "Student record not found."}), 404

    fees = [dict(r) for r in db.execute(
        """SELECT f.*, s.roll_no, s.full_name, s.father_name, s.class_name, s.section, s.session,
                  s.parent_whatsapp, s.student_whatsapp, s.phone, s.photo_url
           FROM fee_records f JOIN students s ON s.id = f.student_id
           WHERE f.student_id = ? ORDER BY f.id DESC""", (sid,)
    ).fetchall()]
    payment_logs = [dict(r) for r in db.execute(
        "SELECT * FROM fee_payments_log WHERE student_id = ? ORDER BY id DESC", (sid,)
    ).fetchall()]
    attendance = [dict(r) for r in db.execute(
        "SELECT * FROM attendance WHERE student_id = ? ORDER BY att_date DESC", (sid,)
    ).fetchall()]
    total_att = len(attendance)
    present_att = sum(1 for a in attendance if a["status"] == "Present")
    att_pct = round((present_att / total_att) * 100, 1) if total_att else 0.0
    results = [dict(r) for r in db.execute(
        "SELECT * FROM results WHERE student_id = ? ORDER BY id DESC", (sid,)
    ).fetchall()]
    tests = [dict(r) for r in db.execute("SELECT * FROM test_schedules ORDER BY test_date ASC").fetchall()]
    events = [dict(r) for r in db.execute("SELECT * FROM events ORDER BY event_date ASC").fetchall()]

    return jsonify({
        "student": dict(student),
        "fees": fees,
        "payment_logs": payment_logs,
        "attendance": attendance,
        "attendance_pct": att_pct,
        "results": results,
        "tests": tests,
        "events": events,
    })


# ==================== 3. STUDENTS & ADMISSION ====================
@app.route("/api/students/lookup", methods=["GET"])
@login_required(["super_admin", "principal", "office", "fee_collector", "clerk", "teacher"])
def api_students_lookup():
    db = get_db()
    rows = db.execute(
        "SELECT id, roll_no, full_name, class_name, photo_url FROM students WHERE status = 'active' ORDER BY roll_no"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/students", methods=["GET", "POST"])
@login_required()
def api_students():
    db = get_db()
    user = g.current_user
    policy = get_security_policy(db)

    if request.method == "GET":
        q = (request.args.get("q") or "").strip()
        class_filter = (request.args.get("class_name") or "").strip()

        if user["role"] == "student":
            rows = db.execute("SELECT * FROM students WHERE id = ?", (user["student_id"],)).fetchall()
            return jsonify([dict(r) for r in rows])

        if user["role"] == "fee_collector" and policy["collector_fees_only"]:
            return jsonify({"error": "Security Policy: Fee Collector only has access to Fees & Defaulters."}), 403
        if user["role"] == "clerk" and policy["clerk_restrict_students"]:
            return jsonify({"error": "Security Policy: Clerk cannot access Student Directory."}), 403

        if user["role"] not in ("super_admin", "principal", "office", "teacher", "fee_collector", "clerk"):
            return jsonify({"error": "Access Denied."}), 403

        query = "SELECT * FROM students WHERE 1=1"
        params = []
        if q:
            query += " AND (roll_no LIKE ? OR full_name LIKE ? OR father_name LIKE ? OR phone LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q, like_q, like_q])
        if class_filter:
            query += " AND class_name LIKE ?"
            params.append(f"%{class_filter}%")
        query += " ORDER BY id DESC"
        return jsonify([dict(r) for r in db.execute(query, params).fetchall()])

    allowed_admit = ["super_admin", "principal", "office"]
    if not policy["collector_fees_only"]:
        allowed_admit.append("fee_collector")

    if user["role"] not in allowed_admit:
        return jsonify({"error": "Security Access Denied: Only Owner or Admin Office can enroll students."}), 403

    data = request.get_json() or {}
    for field in ["roll_no", "full_name", "father_name", "class_name", "phone", "parent_whatsapp"]:
        if not (data.get(field) or "").strip():
            return jsonify({"error": f"Field '{field}' is required."}), 400

    settings = get_public_settings(db)
    session = (data.get("session") or settings["current_session"]).strip()
    total_course_fee = float(data.get("tuition_fee") or 0)
    other_charges = float(data.get("other_charges") or 0)
    other_charges_label = (data.get("other_charges_label") or "Lab & Registration").strip()
    admission_date = (data.get("admission_date") or date.today().isoformat()).strip()
    photo_url = (data.get("photo_url") or "").strip()
    student_whatsapp = (data.get("student_whatsapp") or "").strip()

    portal_username = (data.get("portal_username") or data["roll_no"]).strip()
    portal_password = (data.get("portal_password") or "student123").strip()

    try:
        cur = db.cursor()
        cur.execute(
            """INSERT INTO students (roll_no, full_name, father_name, class_name, section, session, phone, parent_whatsapp, student_whatsapp, email, address, admission_date, tuition_fee, other_charges_label, other_charges, portal_username, portal_password, status, photo_url)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)""",
            (
                data["roll_no"].strip(), data["full_name"].strip(), data["father_name"].strip(),
                data["class_name"].strip(), (data.get("section") or "A").strip(), session,
                data["phone"].strip(), data["parent_whatsapp"].strip(), student_whatsapp,
                (data.get("email") or "").strip(), (data.get("address") or "").strip(),
                admission_date, total_course_fee, other_charges_label, other_charges,
                portal_username, portal_password, photo_url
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
                student_id, f"Course Fee / {session}", total_course_fee, other_charges, other_charges_label,
                fine_enabled, fine_percent, fine_amount, (data.get("fine_reason") or "").strip(),
                total_payable, paid_now, fee_status, admission_date,
                date.today().isoformat() if paid_now > 0 else None,
                receipt_no, user["full_name"] if paid_now > 0 else "",
            ),
        )
        fee_record_id = cur.lastrowid

        paid_wa_link = ""
        if paid_now > 0:
            cur.execute(
                "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fee_record_id, student_id, paid_now, date.today().isoformat(), receipt_no, user["full_name"], "Paid at Admission"),
            )
            rem = max(0, round(total_payable - paid_now, 2))
            p_phone = format_wa_phone(data["parent_whatsapp"])
            wa_msg = (
                f"Assalam-o-Alaikum! {settings['college_name']} Fee Paid Receipt:\n"
                f"Student: {data['full_name'].strip()} (Roll: {data['roll_no'].strip()})\n"
                f"Receipt No: {receipt_no}\n"
                f"Amount Paid: PKR {int(paid_now):,}\n"
                f"Remaining Balance: PKR {int(rem):,}\n"
                f"Portal Login: {portal_username} / {portal_password}"
            )
            paid_wa_link = f"https://wa.me/{p_phone}?text={urllib.parse.quote(wa_msg)}"

        cur.execute(
            """INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role, student_id)
               VALUES (?, ?, ?, ?, 'student', ?)""",
            (portal_username, f"Student ({data['roll_no'].strip()})", (data.get("email") or "").strip(), generate_password_hash(portal_password), student_id),
        )
        db.commit()
        return jsonify({
            "message": f"Student admitted! Login: {portal_username} / {portal_password}",
            "id": student_id,
            "paid_whatsapp_link": paid_wa_link,
            "login": {"username": portal_username, "password": portal_password}
        }), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Roll Number or Portal Username already exists."}), 400


@app.route("/api/students/<int:student_id>", methods=["GET", "PUT", "DELETE"])
@login_required()
def api_student_profile(student_id):
    user = g.current_user
    db = get_db()
    policy = get_security_policy(db)

    if user["role"] == "student" and user["student_id"] != student_id:
        return jsonify({"error": "Access Denied."}), 403
    if user["role"] == "clerk" and policy["clerk_restrict_students"]:
        return jsonify({"error": "Security Policy: Clerk cannot view or modify student records."}), 403
    if user["role"] == "fee_collector" and policy["collector_fees_only"]:
        return jsonify({"error": "Security Policy: Fee Collector only has access to Fees."}), 403

    student = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        return jsonify({"error": "Student not found."}), 404

    if request.method == "DELETE":
        if user["role"] not in ADMIN_OFFICE_ROLES:
            return jsonify({"error": "Security Access Denied: Only Owner or Admin Office can delete students."}), 403
        db.execute("DELETE FROM users WHERE student_id = ?", (student_id,))
        db.execute("DELETE FROM students WHERE id = ?", (student_id,))
        db.commit()
        return jsonify({"message": f"Student {student['roll_no']} ({student['full_name']}) removed successfully."})

    if request.method == "PUT":
        if user["role"] not in ADMIN_OFFICE_ROLES:
            return jsonify({"error": "Security Access Denied: Only Owner or Admin Office can edit student records."}), 403
        data = request.get_json() or {}
        new_roll = (data.get("roll_no") or student["roll_no"]).strip()
        new_pass = (data.get("portal_password") or student["portal_password"] or "student123").strip()
        p_user = (data.get("portal_username") or student["portal_username"] or new_roll).strip()
        photo_val = student["photo_url"]
        if "photo_url" in data and data["photo_url"] is not None:
            photo_val = data["photo_url"].strip()

        try:
            db.execute(
                """UPDATE students SET
                    roll_no = ?, full_name = ?, father_name = ?, class_name = ?, section = ?,
                    session = ?, admission_date = ?, phone = ?, parent_whatsapp = ?, student_whatsapp = ?, email = ?,
                    address = ?, tuition_fee = ?, other_charges_label = ?, other_charges = ?,
                    portal_username = ?, portal_password = ?, photo_url = ?, status = ?
                   WHERE id = ?""",
                (
                    new_roll,
                    (data.get("full_name") or student["full_name"]).strip(),
                    (data.get("father_name") or student["father_name"]).strip(),
                    (data.get("class_name") or student["class_name"]).strip(),
                    (data.get("section") or student["section"]).strip(),
                    (data.get("session") or student["session"]).strip(),
                    (data.get("admission_date") or student["admission_date"]).strip(),
                    (data.get("phone") or student["phone"]).strip(),
                    (data.get("parent_whatsapp") or student["parent_whatsapp"]).strip(),
                    (data.get("student_whatsapp") if data.get("student_whatsapp") is not None else (student["student_whatsapp"] or "")).strip(),
                    (data.get("email") if data.get("email") is not None else (student["email"] or "")).strip(),
                    (data.get("address") if data.get("address") is not None else (student["address"] or "")).strip(),
                    float(data.get("tuition_fee") if data.get("tuition_fee") not in (None, "") else student["tuition_fee"]),
                    (data.get("other_charges_label") or student["other_charges_label"]).strip(),
                    float(data.get("other_charges") if data.get("other_charges") not in (None, "") else student["other_charges"]),
                    p_user, new_pass,
                    photo_val,
                    (data.get("status") or student["status"]).strip(),
                    student_id
                )
            )
            existing_user = db.execute("SELECT id FROM users WHERE student_id = ?", (student_id,)).fetchone()
            if existing_user:
                db.execute("UPDATE users SET password_hash = ?, username = ?, full_name = ? WHERE student_id = ?",
                           (generate_password_hash(new_pass), p_user, f"Student ({new_roll})", student_id))
            else:
                db.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role, student_id) VALUES (?, ?, ?, ?, 'student', ?)",
                           (p_user, f"Student ({new_roll})", student["email"] or "", generate_password_hash(new_pass), student_id))
            db.commit()
            return jsonify({"message": "All student admission details & photo updated successfully."})
        except sqlite3.IntegrityError:
            return jsonify({"error": "Roll Number or Portal Username already exists."}), 400

    fees = [dict(r) for r in db.execute("SELECT * FROM fee_records WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()]
    payment_logs = [dict(r) for r in db.execute("SELECT * FROM fee_payments_log WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()]
    attendance = [dict(r) for r in db.execute("SELECT * FROM attendance WHERE student_id = ? ORDER BY att_date DESC", (student_id,)).fetchall()]
    results = [dict(r) for r in db.execute("SELECT * FROM results WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()]
    total_att = len(attendance)
    present_att = sum(1 for a in attendance if a["status"] == "Present")
    att_pct = round((present_att / total_att) * 100, 1) if total_att else 0.0

    return jsonify({
        "student": dict(student),
        "fees": fees,
        "payment_logs": payment_logs,
        "attendance": attendance,
        "attendance_pct": att_pct,
        "results": results
    })


# ==================== 4. FEES, VOUCHERS & AUTO WHATSAPP RECEIPT ====================
@app.route("/api/fees", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "fee_collector", "student"])
def api_get_fees():
    db = get_db()
    user = g.current_user

    if request.method == "POST":
        if user["role"] not in ("super_admin", "principal", "office", "fee_collector"):
            return jsonify({"error": "Security Access Denied: Students cannot generate fee vouchers."}), 403
        data = request.get_json() or {}
        sid = data.get("student_id")
        student = db.execute("SELECT * FROM students WHERE id = ?", (sid,)).fetchone()
        if not student:
            return jsonify({"error": "Student not found."}), 404

        title = (data.get("month_title") or f"Fee Voucher ({date.today().strftime('%b %Y')})").strip()
        tuition = float(data.get("tuition_amount") or 0)
        other = float(data.get("other_charges") or 0)
        other_note = (data.get("other_charges_note") or "Misc Charges").strip()
        fine_on = 1 if data.get("fine_enabled") else 0
        fine_pct = float(data.get("fine_percent") or 0) if fine_on else 0.0
        base = tuition + other
        fine_amt = round(base * (fine_pct / 100.0), 2) if fine_on else 0.0
        total_payable = round(base + fine_amt, 2)
        paid_now = float(data.get("paid_now") or 0)
        paid_now = min(total_payable, max(0.0, paid_now))
        status = "paid" if (paid_now >= total_payable and total_payable > 0) else ("partial" if paid_now > 0 else "unpaid")
        due_date = (data.get("due_date") or (date.today() + timedelta(days=10)).isoformat()).strip()
        paid_dt = date.today().isoformat() if paid_now > 0 else None
        receipt_no = f"RCP-V-{int(datetime.now().timestamp()) % 100000}" if paid_now > 0 else ""

        cur = db.cursor()
        cur.execute(
            """INSERT INTO fee_records (student_id, month_title, tuition_amount, other_charges, other_charges_note, fine_enabled, fine_percent, fine_amount, fine_reason, total_payable, paid_amount, status, due_date, paid_date, receipt_no, collected_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (sid, title, tuition, other, other_note, fine_on, fine_pct, fine_amt, (data.get("fine_reason") or "").strip(), total_payable, paid_now, status, due_date, paid_dt, receipt_no, user["full_name"] if paid_now > 0 else "")
        )
        fid = cur.lastrowid
        if paid_now > 0:
            cur.execute(
                "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fid, sid, paid_now, paid_dt, receipt_no, user["full_name"], f"Voucher Created ({title})"),
            )
        db.commit()

        settings = get_public_settings(db)
        p_phone = format_wa_phone(student["parent_whatsapp"] or student["phone"])
        s_phone = format_wa_phone(student["student_whatsapp"] or student["phone"])
        rem = max(0.0, round(total_payable - paid_now, 2))
        demand_msg = (
            f"Assalam-o-Alaikum! {settings['college_name']} ({settings['campus_location']}) Fee Voucher:\n"
            f"Student: {student['full_name']} (Roll: {student['roll_no']}, {student['class_name']})\n"
            f"Voucher: {title}\n"
            f"Total Payable: PKR {int(total_payable):,}\n"
            f"Paid: PKR {int(paid_now):,} | Remaining: PKR {int(rem):,} ({status.upper()})\n"
            f"Due Date: {due_date}\n"
            f"Bank: {settings['bank_name']} (A/C: {settings['bank_account_no']})"
        )
        api_sent_father = try_auto_whatsapp_api(db, p_phone, demand_msg)
        api_sent_student = try_auto_whatsapp_api(db, s_phone, demand_msg) if s_phone and s_phone != p_phone else False
        demand_wa_link = f"https://wa.me/{p_phone}?text={urllib.parse.quote(demand_msg)}"
        student_wa_link = f"https://wa.me/{s_phone}?text={urllib.parse.quote(demand_msg)}" if s_phone else ""

        return jsonify({
            "message": f"Voucher generated ({status.upper()}) for {student['full_name']}!",
            "id": fid,
            "demand_whatsapp_link": demand_wa_link,
            "student_whatsapp_link": student_wa_link,
            "whatsapp_api_sent": api_sent_father or api_sent_student
        }), 201

    status_filter = (request.args.get("status") or "").strip()
    q = (request.args.get("q") or "").strip()

    query = """SELECT f.*, s.roll_no, s.full_name, s.father_name, s.class_name, s.section, s.session,
                      s.parent_whatsapp, s.student_whatsapp, s.phone, s.photo_url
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

    log_query = """SELECT p.*, s.roll_no, s.full_name, s.class_name, s.photo_url, s.parent_whatsapp, s.student_whatsapp, s.phone, f.month_title, f.total_payable, f.paid_amount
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


@app.route("/api/fees/collect/<int:fee_id>", methods=["POST"])
@login_required(["super_admin", "principal", "office", "fee_collector"])
def api_collect_fee(fee_id):
    data = request.get_json() or {}
    db = get_db()
    fee = db.execute("SELECT * FROM fee_records WHERE id = ?", (fee_id,)).fetchone()
    if not fee:
        return jsonify({"error": "Fee record not found."}), 404

    student = db.execute("SELECT * FROM students WHERE id = ?", (fee["student_id"],)).fetchone()

    fine_enabled = 1 if data.get("fine_enabled") else fee["fine_enabled"]
    fine_percent = float(data.get("fine_percent") if data.get("fine_enabled") else fee["fine_percent"])
    base = fee["tuition_amount"] + fee["other_charges"]
    fine_amount = round(base * (fine_percent / 100.0), 2) if fine_enabled else 0.0
    total_payable = round(base + fine_amount, 2)

    pay_amount = float(data.get("pay_amount") or 0)
    if pay_amount <= 0:
        return jsonify({"error": "Payment amount must be greater than 0."}), 400

    new_paid = min(total_payable, round(fee["paid_amount"] + pay_amount, 2))
    remaining = max(0.0, round(total_payable - new_paid, 2))
    status = "paid" if new_paid >= total_payable else "partial"
    receipt_no = f"RCP-{fee_id}-{int(datetime.now().timestamp()) % 10000}"
    paid_dt = date.today().isoformat()

    db.execute(
        """UPDATE fee_records
           SET fine_enabled = ?, fine_percent = ?, fine_amount = ?, fine_reason = ?,
               total_payable = ?, paid_amount = ?, status = ?, paid_date = ?, receipt_no = ?, collected_by = ?
           WHERE id = ?""",
        (
            fine_enabled, fine_percent, fine_amount, (data.get("fine_reason") or fee["fine_reason"] or ""),
            total_payable, new_paid, status, paid_dt, receipt_no, g.current_user["full_name"], fee_id
        ),
    )
    db.execute(
        "INSERT INTO fee_payments_log (fee_record_id, student_id, amount_paid, payment_date, receipt_no, collected_by, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (fee_id, fee["student_id"], pay_amount, paid_dt, receipt_no, g.current_user["full_name"], (data.get("note") or fee["month_title"])),
    )
    db.commit()

    settings = get_public_settings(db)
    p_phone = format_wa_phone(student["parent_whatsapp"] or student["phone"])
    s_phone = format_wa_phone(student["student_whatsapp"] or student["phone"])
    wa_receipt_msg = (
        f"Assalam-o-Alaikum! {settings['college_name']} ({settings['campus_location']}) Fee PAID Receipt:\n"
        f"Student: {student['full_name']} (Roll: {student['roll_no']}, {student['class_name']})\n"
        f"Receipt No: {receipt_no} | Date: {paid_dt}\n"
        f"Fee Title: {fee['month_title']}\n"
        f"Paid Now: PKR {int(pay_amount):,}\n"
        f"Total Paid: PKR {int(new_paid):,} / PKR {int(total_payable):,}\n"
        f"Remaining Balance: PKR {int(remaining):,} ({status.upper()})\n"
        f"JazakAllah Khair!"
    )
    api_sent = try_auto_whatsapp_api(db, p_phone, wa_receipt_msg)
    if s_phone and s_phone != p_phone:
        try_auto_whatsapp_api(db, s_phone, wa_receipt_msg)

    paid_wa_link = f"https://wa.me/{p_phone}?text={urllib.parse.quote(wa_receipt_msg)}"
    student_wa_link = f"https://wa.me/{s_phone}?text={urllib.parse.quote(wa_receipt_msg)}" if s_phone else ""

    return jsonify({
        "message": f"Fee submitted! Receipt: {receipt_no}",
        "receipt_no": receipt_no,
        "student_name": student["full_name"],
        "paid_whatsapp_link": paid_wa_link,
        "student_whatsapp_link": student_wa_link,
        "whatsapp_api_sent": api_sent
    })


# ==================== 5. TEACHERS (OWNER + OFFICE + CLERK + PHOTO + TIMETABLE) ====================
@app.route("/api/teachers", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_teachers():
    db = get_db()
    user = g.current_user
    if request.method == "GET":
        teachers = [dict(r) for r in db.execute("SELECT * FROM teachers ORDER BY id DESC").fetchall()]
        for t in teachers:
            if user["role"] not in ADMIN_OFFICE_ROLES:
                t.pop("salary", None)
            t["timetable"] = [dict(x) for x in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? ORDER BY day_of_week, start_time", (t["id"],)).fetchall()]
        return jsonify(teachers)

    if user["role"] not in ("super_admin", "principal", "office", "clerk"):
        return jsonify({"error": "Security Access Denied: Only Owner, Office, or Clerk can add teachers."}), 403

    data = request.get_json() or {}
    emp_code = data.get("emp_code", "").strip()
    full_name = data.get("full_name", "").strip()
    if not emp_code or not full_name:
        return jsonify({"error": "Employee code and Name are required."}), 400

    password = (data.get("password") or "teacher123").strip()
    p_hash = generate_password_hash(password)

    try:
        cur = db.cursor()
        cur.execute(
            """INSERT INTO teachers (emp_code, full_name, qualification, department, main_subject, phone, email, address, joining_date, salary, bio, photo_url, password_hash)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                emp_code, full_name, (data.get("qualification") or "M.Phil").strip(),
                (data.get("department") or "General").strip(), (data.get("main_subject") or "").strip(), (data.get("phone") or "").strip(),
                (data.get("email") or "").strip(), (data.get("address") or "").strip(), data.get("joining_date") or date.today().isoformat(),
                float(data.get("salary") or 0), (data.get("bio") or "").strip(),
                (data.get("photo_url") or "").strip(), p_hash
            ),
        )
        teacher_id = cur.lastrowid
        cur.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, 'teacher')",
                    (emp_code, full_name, data.get("email", ""), p_hash))

        for slot in (data.get("timetable") or []):
            if slot.get("start_time") and slot.get("end_time") and slot.get("room_no"):
                cur.execute(
                    "INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (teacher_id, slot.get("day_of_week") or "Monday", slot["start_time"], slot["end_time"], slot.get("subject") or data.get("main_subject") or "", slot.get("class_name", ""), slot["room_no"]),
                )

        db.commit()
        return jsonify({"message": f"Teacher added with picture & timetable! Login: {emp_code} / {password}", "id": teacher_id}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Employee Code already exists."}), 400


@app.route("/api/teachers/<int:teacher_id>", methods=["GET", "PUT", "DELETE"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_edit_teacher(teacher_id):
    db = get_db()
    teacher = db.execute("SELECT * FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
    if not teacher:
        return jsonify({"error": "Teacher not found."}), 404

    if request.method == "GET":
        t_dict = dict(teacher)
        if g.current_user["role"] not in ADMIN_OFFICE_ROLES:
            t_dict.pop("salary", None)
        t_dict["timetable"] = [dict(x) for x in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? ORDER BY day_of_week, start_time", (teacher_id,)).fetchall()]
        return jsonify(t_dict)

    if g.current_user["role"] not in ("super_admin", "principal", "office", "clerk"):
        return jsonify({"error": "Security Access Denied: Only Owner, Office, or Clerk can edit or remove teachers."}), 403

    if request.method == "DELETE":
        db.execute("DELETE FROM teacher_timetable WHERE teacher_id = ?", (teacher_id,))
        db.execute("DELETE FROM teachers WHERE id = ?", (teacher_id,))
        db.execute("DELETE FROM users WHERE username = ?", (teacher["emp_code"],))
        db.commit()
        return jsonify({"message": f"Teacher {teacher['emp_code']} and assigned timetable removed."})

    data = request.get_json() or {}
    old_emp_code = teacher["emp_code"]
    emp_code = (data.get("emp_code") or old_emp_code).strip()
    full_name = (data.get("full_name") or teacher["full_name"]).strip()
    photo_url = teacher["photo_url"]
    if "photo_url" in data and data["photo_url"] is not None:
        photo_url = data["photo_url"].strip()

    p_hash = teacher["password_hash"]
    if data.get("password") and data["password"].strip():
        p_hash = generate_password_hash(data["password"].strip())

    try:
        db.execute(
            """UPDATE teachers SET emp_code=?, full_name=?, qualification=?, department=?, main_subject=?, phone=?, email=?, address=?, joining_date=?, salary=?, bio=?, photo_url=?, password_hash=? WHERE id=?""",
            (
                emp_code, full_name,
                (data.get("qualification") if data.get("qualification") is not None else teacher["qualification"]).strip(),
                (data.get("department") if data.get("department") is not None else teacher["department"]).strip(),
                (data.get("main_subject") if data.get("main_subject") is not None else teacher["main_subject"]).strip(),
                (data.get("phone") if data.get("phone") is not None else teacher["phone"]).strip(),
                (data.get("email") if data.get("email") is not None else (teacher["email"] or "")).strip(),
                (data.get("address") if data.get("address") is not None else (teacher["address"] or "")).strip(),
                data.get("joining_date") or teacher["joining_date"],
                float(data.get("salary") if data.get("salary") not in (None, "") else (teacher["salary"] or 0)),
                (data.get("bio") if data.get("bio") is not None else (teacher["bio"] or "")).strip(),
                photo_url, p_hash, teacher_id
            ),
        )
        if old_emp_code != emp_code:
            db.execute("DELETE FROM users WHERE username = ?", (old_emp_code,))
        if p_hash:
            db.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, 'teacher')",
                       (emp_code, full_name, (data.get("email") or teacher["email"] or ""), p_hash))

        if "timetable" in data and isinstance(data["timetable"], list):
            db.execute("DELETE FROM teacher_timetable WHERE teacher_id = ?", (teacher_id,))
            for slot in data["timetable"]:
                if slot.get("start_time") and slot.get("end_time") and slot.get("room_no"):
                    db.execute(
                        "INSERT INTO teacher_timetable (teacher_id, day_of_week, start_time, end_time, subject, class_name, room_no) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (teacher_id, slot.get("day_of_week") or "Monday", slot["start_time"], slot["end_time"], slot.get("subject", ""), slot.get("class_name", ""), slot["room_no"]),
                    )
        db.commit()
        return jsonify({"message": "Teacher profile, picture & assigned lectures updated."})
    except sqlite3.IntegrityError:
        return jsonify({"error": "Employee Code already exists for another teacher."}), 400


@app.route("/api/teachers/search", methods=["GET"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_search_teacher_today():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify([])
    db = get_db()
    today_day = datetime.now().strftime("%A")
    now_hhmm = datetime.now().strftime("%H:%M")
    teachers = db.execute("SELECT * FROM teachers WHERE full_name LIKE ? OR emp_code LIKE ? OR main_subject LIKE ?", (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
    output = []
    for t in teachers:
        slots = [dict(s) for s in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? AND day_of_week = ? ORDER BY start_time", (t["id"], today_day)).fetchall()]
        current_slot = None
        for s in slots:
            s["is_current"] = bool(s["start_time"] <= now_hhmm <= s["end_time"])
            if s["is_current"]:
                current_slot = s
        output.append({"teacher": dict(t), "today_day": today_day, "current_time": now_hhmm, "current_slot": current_slot, "today_timetable": slots})
    return jsonify(output)


@app.route("/api/teachers/my-lectures", methods=["GET"])
@login_required(["teacher", "super_admin", "principal", "office"])
def api_my_lectures():
    db = get_db()
    user = g.current_user
    t_row = None
    if user.get("teacher_id"):
        t_row = db.execute("SELECT * FROM teachers WHERE id = ?", (user["teacher_id"],)).fetchone()
    if not t_row:
        t_row = db.execute("SELECT * FROM teachers WHERE LOWER(emp_code) = LOWER(?) OR LOWER(full_name) = LOWER(?)", (user["username"], user["full_name"])).fetchone()
    if not t_row:
        return jsonify({"teacher": None, "today_day": datetime.now().strftime("%A"), "timetable": []})

    today_day = datetime.now().strftime("%A")
    now_hhmm = datetime.now().strftime("%H:%M")
    tt = [dict(x) for x in db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? ORDER BY day_of_week, start_time", (t_row["id"],)).fetchall()]
    for s in tt:
        s["is_today"] = (s["day_of_week"] == today_day)
        s["is_current"] = bool(s["is_today"] and s["start_time"] <= now_hhmm <= s["end_time"])
    return jsonify({"teacher": dict(t_row), "today_day": today_day, "current_time": now_hhmm, "timetable": tt})


# ==================== 6. ATTENDANCE (ONE-TIME LOCK FOR TEACHERS) ====================
@app.route("/api/attendance", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "teacher", "student"])
def manage_attendance():
    db = get_db()
    user = g.current_user
    policy = get_security_policy(db)
    today = datetime.today().date().isoformat()

    if request.method == "POST":
        if user["role"] not in ("super_admin", "principal", "office", "teacher"):
            return jsonify({"error": "Security Access Denied: Only Teachers, Office, or Owner can mark attendance."}), 403
        data = request.json or {}
        records = data.get("records", [])
        class_name = data.get("class_name", "General")
        att_date = data.get("att_date") or today

        if not records:
            return jsonify({"error": "No student attendance records provided."}), 400

        if user["role"] == "teacher" and policy["teacher_lock_attendance"]:
            already_cnt = db.execute(
                "SELECT COUNT(*) FROM attendance WHERE class_name = ? AND att_date = ?",
                (class_name, att_date)
            ).fetchone()[0]
            if already_cnt > 0:
                return jsonify({
                    "error": f"Attendance Locked! Attendance for {class_name} on {att_date} has already been saved once. Only Owner or Admin can edit it."
                }), 403

        try:
            cur = db.cursor()
            for r in records:
                cur.execute("""
                    INSERT INTO attendance (student_id, class_name, att_date, status, marked_by)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(student_id, att_date) DO UPDATE SET status = excluded.status, marked_by = excluded.marked_by;
                """, (r["student_id"], class_name, att_date, r["status"], user["full_name"]))
            db.commit()
            return jsonify({"success": True, "message": f"Attendance saved for {att_date}! (Locked for teacher re-edits)" if user["role"] == "teacher" else f"Attendance saved for {att_date}!"}), 200
        except Exception as e:
            db.rollback()
            return jsonify({"error": str(e)}), 500
    else:
        if user["role"] == "student":
            rows = [dict(r) for r in db.execute("SELECT * FROM attendance WHERE student_id = ? ORDER BY att_date DESC", (user["student_id"],)).fetchall()]
            return jsonify({"records": rows, "is_locked": True})

        cName = request.args.get("class_name", "")
        att_date = request.args.get("att_date") or today
        students = db.execute("SELECT id, roll_no, full_name, class_name, photo_url FROM students WHERE class_name = ? AND status = 'active' ORDER BY roll_no", (cName,)).fetchall()
        existing = {r["student_id"]: r["status"] for r in db.execute("SELECT student_id, status FROM attendance WHERE class_name = ? AND att_date = ?", (cName, att_date)).fetchall()}
        already_saved = len(existing) > 0
        is_locked = bool(user["role"] == "teacher" and policy["teacher_lock_attendance"] and already_saved)
        records = [{"student_id": s["id"], "roll_no": s["roll_no"], "full_name": s["full_name"], "photo_url": s["photo_url"], "status": existing.get(s["id"], "Present")} for s in students]
        return jsonify({"records": records, "att_date": att_date, "already_saved": already_saved, "is_locked": is_locked})


# ==================== 7. RESULTS (TEACHER + CLERK + OWNER + WHATSAPP) ====================
@app.route("/api/results", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_results():
    db = get_db()
    user = g.current_user

    if request.method == "GET":
        cls = request.args.get("class_name", "").strip()
        sub = request.args.get("subject_name", "").strip()
        q = request.args.get("q", "").strip()

        query = """SELECT r.*, s.roll_no, s.full_name, s.class_name, s.parent_whatsapp, s.student_whatsapp, s.phone, s.photo_url
                   FROM results r JOIN students s ON s.id = r.student_id WHERE 1=1"""
        params = []
        if user["role"] == "student":
            query += " AND r.student_id = ?"
            params.append(user["student_id"])
        else:
            if cls:
                query += " AND s.class_name LIKE ?"
                params.append(f"%{cls}%")
            if q:
                query += " AND (s.roll_no LIKE ? OR s.full_name LIKE ?)"
                params.extend([f"%{q}%", f"%{q}%"])

        query += " ORDER BY r.id DESC"
        rows = [dict(r) for r in db.execute(query, params).fetchall()]

        if sub:
            filtered = []
            for item in rows:
                for i in range(1, 11):
                    if sub.lower() in item.get(f"sub{i}_name", "").lower() and item.get(f"sub{i}_name"):
                        item["selected_sub_name"] = item[f"sub{i}_name"]
                        item["selected_sub_obt"] = item[f"sub{i}_obt"]
                        item["selected_sub_total"] = item[f"sub{i}_total"]
                        filtered.append(item)
                        break
            return jsonify({"results": filtered})

        return jsonify({"results": rows})

    if user["role"] not in ("clerk", "super_admin", "principal", "office", "teacher"):
        return jsonify({"error": "Security Access Denied: Students cannot upload exam results."}), 403

    data = request.get_json() or {}
    student = db.execute("SELECT * FROM students WHERE id = ?", (data.get("student_id"),)).fetchone()
    if not student:
        return jsonify({"error": "Student not found."}), 404

    exam_title = (data.get("exam_title") or "Term Assessment").strip()
    subjects = data.get("subjects") or []
    cols = []
    grand_total = 0.0
    grand_obt = 0.0
    sub_lines = []
    valid_count = 0
    for i in range(10):
        if i < len(subjects) and (subjects[i].get("name") or "").strip():
            s_name = subjects[i]["name"].strip()
            s_tot = float(subjects[i].get("total") or 0)
            s_obt = float(subjects[i].get("obtained") or 0)
            grand_total += s_tot
            grand_obt += s_obt
            cols.extend([s_name, s_tot, s_obt])
            sub_lines.append(f"{s_name}: {int(s_obt)}/{int(s_tot)}")
            valid_count += 1
        else:
            cols.extend(["", 0.0, 0.0])

    if valid_count == 0:
        return jsonify({"error": "Please enter at least one subject with Total and Obtained marks."}), 400

    pct = round((grand_obt / grand_total) * 100, 1) if grand_total > 0 else 0.0
    grade = calc_grade(pct)

    settings = get_public_settings(db)
    parent_phone = format_wa_phone(student["parent_whatsapp"] or student["phone"])

    msg = (
        f"Assalam-o-Alaikum! {settings['college_name']} ({settings['campus_location']}) Result Card:\n"
        f"Student: {student['full_name']} (Roll: {student['roll_no']}, {student['class_name']})\n"
        f"Exam: {exam_title}\n"
        + "\n".join(sub_lines)
        + f"\nTotal: {int(grand_obt)}/{int(grand_total)} ({pct}% - Grade {grade})."
    )
    api_sent = try_auto_whatsapp_api(db, parent_phone, msg)
    wa_link = f"https://wa.me/{parent_phone}?text={urllib.parse.quote(msg)}"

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
        [student["id"], exam_title] + cols + [grand_total, grand_obt, pct, grade, "Sent" if api_sent else "Link Ready", wa_link, user["username"]],
    )
    db.commit()
    return jsonify({"message": "Result saved & WhatsApp message ready!", "percentage": pct, "grade": grade, "whatsapp_link": wa_link}), 201


@app.route("/api/results/<int:result_id>", methods=["DELETE"])
@login_required(["super_admin", "principal", "office", "clerk"])
def api_delete_result(result_id):
    db = get_db()
    db.execute("DELETE FROM results WHERE id = ?", (result_id,))
    db.commit()
    return jsonify({"message": "Result deleted."})


# ==================== 8. TEST SCHEDULES & EVENTS ====================
@app.route("/api/tests", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_tests():
    db = get_db()
    if request.method == "GET":
        return jsonify([dict(r) for r in db.execute("SELECT * FROM test_schedules ORDER BY test_date ASC").fetchall()])

    if g.current_user["role"] not in ("super_admin", "principal", "office", "clerk"):
        return jsonify({"error": "Security Access Denied: Only Clerk, Office, or Owner can schedule tests."}), 403

    data = request.get_json() or {}
    db.execute(
        "INSERT INTO test_schedules (class_name, subject, syllabus, test_date, start_time, end_time, room_no, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (data["class_name"].strip(), data["subject"].strip(), data["syllabus"].strip(), data["test_date"].strip(), data["start_time"].strip(), data["end_time"].strip(), data.get("room_no", "Room 101").strip(), g.current_user["username"]),
    )
    db.commit()
    return jsonify({"message": "Test schedule published!"}), 201


@app.route("/api/tests/<int:test_id>", methods=["PUT", "DELETE"])
@login_required(["super_admin", "principal", "office", "clerk"])
def api_modify_test(test_id):
    db = get_db()
    if request.method == "DELETE":
        db.execute("DELETE FROM test_schedules WHERE id = ?", (test_id,))
        db.commit()
        return jsonify({"message": "Test schedule deleted."})

    data = request.get_json() or {}
    db.execute(
        "UPDATE test_schedules SET class_name=?, subject=?, syllabus=?, test_date=?, start_time=?, end_time=?, room_no=? WHERE id=?",
        (data["class_name"].strip(), data["subject"].strip(), data["syllabus"].strip(), data["test_date"].strip(), data["start_time"].strip(), data["end_time"].strip(), data.get("room_no", "Room 101").strip(), test_id),
    )
    db.commit()
    return jsonify({"message": "Test schedule updated!"})


@app.route("/api/events", methods=["GET", "POST"])
@login_required(["super_admin", "principal", "office", "clerk", "teacher", "student"])
def api_events():
    db = get_db()
    if request.method == "GET":
        return jsonify([dict(r) for r in db.execute("SELECT * FROM events ORDER BY event_date ASC").fetchall()])

    if g.current_user["role"] not in ("super_admin", "principal", "office", "clerk"):
        return jsonify({"error": "Security Access Denied: Only Clerk, Office, or Owner can post events."}), 403

    data = request.get_json() or {}
    db.execute(
        "INSERT INTO events (title, event_date, event_time, venue, description, created_by) VALUES (?, ?, ?, ?, ?, ?)",
        (data["title"].strip(), data["event_date"].strip(), data.get("event_time", "10:00 AM").strip(), data.get("venue", "Main Hall").strip(), data["description"].strip(), g.current_user["username"]),
    )
    db.commit()
    return jsonify({"message": "Event announced!"}), 201


@app.route("/api/events/<int:event_id>", methods=["PUT", "DELETE"])
@login_required(["super_admin", "principal", "office", "clerk"])
def api_modify_event(event_id):
    db = get_db()
    if request.method == "DELETE":
        db.execute("DELETE FROM events WHERE id = ?", (event_id,))
        db.commit()
        return jsonify({"message": "Event deleted."})

    data = request.get_json() or {}
    db.execute(
        "UPDATE events SET title=?, event_date=?, event_time=?, venue=?, description=? WHERE id=?",
        (data["title"].strip(), data["event_date"].strip(), data.get("event_time", "10:00 AM").strip(), data.get("venue", "Main Hall").strip(), data["description"].strip(), event_id),
    )
    db.commit()
    return jsonify({"message": "Event updated!"})


# ==================== 9. SETTINGS & SECURITY ACCESS CONTROL ====================
@app.route("/api/settings", methods=["GET", "PUT"])
@login_required(ADMIN_OFFICE_ROLES)
def api_settings():
    db = get_db()
    if request.method == "GET":
        return jsonify(dict(db.execute("SELECT * FROM settings WHERE id = 1").fetchone()))

    data = request.get_json() or {}
    curr = db.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    logo_val = curr["college_logo_url"]
    if "college_logo_url" in data and data["college_logo_url"] is not None:
        logo_val = data["college_logo_url"].strip()

    db.execute(
        """UPDATE settings SET
            college_name=?, campus_location=?, campus_place=?, campuses_list=?, contact_phone=?,
            bank_name=?, bank_account_no=?, college_logo_url=?, current_session=?,
            default_fine_percent=?, whatsapp_api_url=?, whatsapp_api_token=?, gemini_api_key=?, updated_at=CURRENT_TIMESTAMP
           WHERE id=1""",
        (
            (data.get("college_name") or curr["college_name"]).strip(),
            (data.get("campus_location") or curr["campus_location"]).strip(),
            (data.get("campus_place") if data.get("campus_place") is not None else (curr["campus_place"] or "")).strip(),
            (data.get("campuses_list") if data.get("campuses_list") is not None else (curr["campuses_list"] or "")).strip(),
            (data.get("contact_phone") or curr["contact_phone"]).strip(),
            (data.get("bank_name") or curr["bank_name"]).strip(),
            (data.get("bank_account_no") or curr["bank_account_no"]).strip(),
            logo_val,
            (data.get("current_session") or curr["current_session"]).strip(),
            float(data.get("default_fine_percent") if data.get("default_fine_percent") not in (None, "") else (curr["default_fine_percent"] or 5.0)),
            (data.get("whatsapp_api_url") if data.get("whatsapp_api_url") is not None else (curr["whatsapp_api_url"] or "")).strip(),
            (data.get("whatsapp_api_token") if data.get("whatsapp_api_token") is not None else (curr["whatsapp_api_token"] or "")).strip(),
            (data.get("gemini_api_key") if data.get("gemini_api_key") is not None else (curr["gemini_api_key"] or "")).strip(),
        )
    )
    db.commit()
    return jsonify({"message": "College settings, campuses & branding updated everywhere!"})


@app.route("/api/security", methods=["GET", "PUT"])
@login_required(ADMIN_OFFICE_ROLES)
def api_security():
    db = get_db()
    if request.method == "GET":
        policy = get_security_policy(db)
        raw_users = db.execute(
            """SELECT id, username, role, is_active, created_at
               FROM users
               WHERE role != 'student'
               ORDER BY CASE role
                 WHEN 'super_admin' THEN 1
                 WHEN 'office' THEN 2
                 WHEN 'principal' THEN 3
                 WHEN 'fee_collector' THEN 4
                 WHEN 'clerk' THEN 5
                 WHEN 'teacher' THEN 6
                 ELSE 7 END, id ASC"""
        ).fetchall()
        users = []
        for u in raw_users:
            d = dict(u)
            d["role_label"] = ROLE_LABELS.get(d["role"], d["role"])
            users.append(d)
        return jsonify({"policy": policy, "users": users})

    data = request.get_json() or {}
    db.execute(
        """UPDATE settings SET
            teacher_lock_attendance = ?,
            collector_fees_only = ?,
            clerk_restrict_students = ?,
            student_read_only = ?,
            updated_at = CURRENT_TIMESTAMP
           WHERE id = 1""",
        (
            1 if data.get("teacher_lock_attendance", True) else 0,
            1 if data.get("collector_fees_only", True) else 0,
            1 if data.get("clerk_restrict_students", True) else 0,
            1 if data.get("student_read_only", True) else 0,
        )
    )
    db.commit()
    return jsonify({"message": "Security policies saved & enforced across all portals!", "policy": get_security_policy(db)})


@app.route("/api/security/users", methods=["POST"])
@login_required(ADMIN_OFFICE_ROLES)
def api_security_create_user():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    role = (data.get("role") or "clerk").strip()
    role_title = ROLE_LABELS.get(role, role)
    full_name = (data.get("full_name") or role_title).strip()
    email = (data.get("email") or "").strip()

    if role not in ("super_admin", "office", "principal", "fee_collector", "clerk", "teacher"):
        return jsonify({"error": "Invalid role selected."}), 400
    if not username or not password:
        return jsonify({"error": "Username and Password are required."}), 400

    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (username, full_name, email, password_hash, role, is_active) VALUES (?, ?, ?, ?, ?, 1)",
            (username, full_name, email, generate_password_hash(password), role)
        )
        db.commit()
        return jsonify({"message": f"Role account '{username}' ({role_title}) created successfully!"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists."}), 400


@app.route("/api/security/users/<int:user_id>", methods=["PUT"])
@login_required(ADMIN_OFFICE_ROLES)
def api_security_update_user(user_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not target:
        return jsonify({"error": "User account not found."}), 404

    data = request.get_json() or {}
    if target["id"] == g.current_user["id"] and data.get("is_active") is False:
        return jsonify({"error": "You cannot suspend your own logged-in account."}), 400

    new_active = target["is_active"]
    if "is_active" in data and data["is_active"] is not None:
        new_active = 1 if data["is_active"] else 0

    new_role = (data.get("role") or target["role"]).strip()
    if new_role not in ("super_admin", "office", "principal", "fee_collector", "clerk", "teacher", "student"):
        new_role = target["role"]

    if data.get("new_password") and str(data["new_password"]).strip():
        new_pass = str(data["new_password"]).strip()
        new_hash = generate_password_hash(new_pass)
        db.execute(
            "UPDATE users SET password_hash = ?, is_active = ?, role = ? WHERE id = ?",
            (new_hash, new_active, new_role, user_id)
        )
        if target["student_id"]:
            db.execute("UPDATE students SET portal_password = ? WHERE id = ?", (new_pass, target["student_id"]))
        if target["role"] == "teacher":
            db.execute("UPDATE teachers SET password_hash = ? WHERE LOWER(emp_code) = LOWER(?)", (new_hash, target["username"]))
    else:
        db.execute("UPDATE users SET is_active = ?, role = ? WHERE id = ?", (new_active, new_role, user_id))

    db.commit()
    return jsonify({"message": f"Security settings updated for '{target['username']}'."})


@app.route("/api/security/reset-by-username", methods=["POST"])
@login_required(ADMIN_OFFICE_ROLES)
def api_security_reset_by_username():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    new_pass = (data.get("new_password") or "").strip()
    if not username or not new_pass:
        return jsonify({"error": "Username / Roll No / Emp Code and New Password are required."}), 400

    db = get_db()
    new_hash = generate_password_hash(new_pass)
    updated = False

    u = db.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()
    if u:
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, u["id"]))
        updated = True

    st = db.execute("SELECT * FROM students WHERE LOWER(roll_no) = LOWER(?) OR LOWER(portal_username) = LOWER(?)", (username, username)).fetchone()
    if st:
        db.execute("UPDATE students SET portal_password = ? WHERE id = ?", (new_pass, st["id"]))
        db.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role, student_id, is_active) VALUES (?, ?, ?, ?, 'student', ?, 1)",
                   (st["portal_username"] or st["roll_no"], f"Student ({st['roll_no']})", st["email"] or "", new_hash, st["id"]))
        updated = True

    tch = db.execute("SELECT * FROM teachers WHERE LOWER(emp_code) = LOWER(?)", (username,)).fetchone()
    if tch:
        db.execute("UPDATE teachers SET password_hash = ? WHERE id = ?", (new_hash, tch["id"]))
        db.execute("INSERT OR REPLACE INTO users (username, full_name, email, password_hash, role, is_active) VALUES (?, ?, ?, ?, 'teacher', 1)",
                   (tch["emp_code"], tch["full_name"], tch["email"] or "", new_hash))
        updated = True

    if not updated:
        return jsonify({"error": f"No account found for '{username}'."}), 404

    db.commit()
    return jsonify({"message": f"Password reset successfully for '{username}'!"})


# ==================== 10. UNIVERSAL SMART AI CHATBOT ====================
def format_student_full_reply(db, s, ask_focus="all", role="super_admin"):
    sid = s["id"]
    fee = db.execute("SELECT COALESCE(SUM(total_payable),0) as due, COALESCE(SUM(paid_amount),0) as paid FROM fee_records WHERE student_id = ?", (sid,)).fetchone()
    total_due = round(fee["due"], 2)
    total_paid = round(fee["paid"], 2)
    bal = max(0.0, round(total_due - total_paid, 2))
    att = db.execute("SELECT COUNT(*) as t, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as p, SUM(CASE WHEN status='Absent' THEN 1 ELSE 0 END) as a, SUM(CASE WHEN status='Leave' THEN 1 ELSE 0 END) as l FROM attendance WHERE student_id = ?", (sid,)).fetchone()
    pct = round((att["p"] / att["t"]) * 100, 1) if att["t"] else 0.0

    results = db.execute("SELECT * FROM results WHERE student_id = ? ORDER BY id DESC LIMIT 3", (sid,)).fetchall()
    res_lines = []
    for res in results:
        subs = []
        for i in range(1, 11):
            if res[f"sub{i}_name"]:
                subs.append(f"{res[f'sub{i}_name']}: {int(res[f'sub{i}_obt'])}/{int(res[f'sub{i}_total'])}")
        res_lines.append(f"• {res['exam_title']}: {int(res['grand_obtained'])}/{int(res['grand_total'])} ({res['percentage']}% | Grade {res['grade']})\n  Subjects: {', '.join(subs)}")

    if ask_focus == "fee" or role == "fee_collector":
        fee_rows = db.execute("SELECT month_title, total_payable, paid_amount, status, receipt_no FROM fee_records WHERE student_id = ? ORDER BY id DESC", (sid,)).fetchall()
        vouchers = [f"• {fr['month_title']}: Total PKR {int(fr['total_payable']):,} | Paid PKR {int(fr['paid_amount']):,} | Status: {fr['status'].upper()}" for fr in fee_rows]
        return (
            f"💰 Fee Summary for {s['full_name']} ({s['roll_no']} - {s['class_name']}):\n"
            f"• Father: {s['father_name']} | Father WA: {s['parent_whatsapp']}\n"
            f"• Total Fee: PKR {int(total_due):,}\n"
            f"• Total Paid: PKR {int(total_paid):,}\n"
            f"• Pending Balance: PKR {int(bal):,}\n"
            + "\n".join(vouchers)
        )

    if ask_focus == "result":
        if not res_lines:
            return f"📊 {s['full_name']} ({s['roll_no']}): Abhi tak koi exam result upload nahi hua."
        return f"📊 Exam Results for {s['full_name']} ({s['roll_no']} - {s['class_name']}):\n" + "\n".join(res_lines)

    if ask_focus == "attendance":
        return (
            f"📋 Attendance for {s['full_name']} ({s['roll_no']} - {s['class_name']}):\n"
            f"• Attendance Rate: {pct}%\n"
            f"• Present: {att['p'] or 0} | Absent: {att['a'] or 0} | Leave: {att['l'] or 0} (Total Marked: {att['t'] or 0})"
        )

    return (
        f"🎓 Complete Profile ({s['roll_no']}):\n"
        f"• Name: {s['full_name']} S/O {s['father_name']}\n"
        f"• Class: {s['class_name']} ({s['section']}) | Phone: {s['phone']}\n"
        f"• Attendance: {pct}% (Present: {att['p'] or 0}, Absent: {att['a'] or 0}, Leave: {att['l'] or 0})\n"
        f"• Total Fee: PKR {int(total_due):,} | Paid: PKR {int(total_paid):,} | Pending Balance: PKR {int(bal):,}\n"
        f"• Latest Result: {res_lines[0] if res_lines else 'Not uploaded yet'}"
    )


@app.route("/api/chatbot", methods=["POST"])
@login_required()
def api_chatbot():
    data = request.get_json() or {}
    msg = (data.get("message") or "").strip()
    if not msg:
        return jsonify({"reply": "Assalam-o-Alaikum! Main aapka Campus AI Assistant hoon. Apna sawal likhein ya mic use karein."})

    lower = msg.lower()
    db = get_db()
    user = g.current_user
    role = user["role"]
    settings = dict(db.execute("SELECT * FROM settings WHERE id = 1").fetchone())
    today_day = datetime.now().strftime("%A")

    ask_fee = any(k in lower for k in ["fee", "fees", "balance", "paid", "unpaid", "defaulter", "pending", "baqi", "challan", "voucher", "kitna", "hisab"])
    ask_res = any(k in lower for k in ["result", "marks", "number", "grade", "percentage", "exam", "report card"])
    ask_att = any(k in lower for k in ["attendance", "hazri", "present", "absent", "leave"])

    if "paid student" in lower and "unpaid" not in lower:
        if role not in ("super_admin", "principal", "office", "fee_collector"):
            return jsonify({"reply": "Security Policy: Fee records are accessible to Owner, Admin, and Fee Collector."})
        paid_rows = db.execute(
            """SELECT s.roll_no, s.full_name, s.class_name, SUM(f.paid_amount) as paid
               FROM fee_records f JOIN students s ON s.id = f.student_id
               GROUP BY s.id HAVING SUM(f.total_payable - f.paid_amount) <= 0"""
        ).fetchall()
        lines = [f"✅ Fully Paid Students ({len(paid_rows)}):"]
        for r in paid_rows[:12]:
            lines.append(f"• {r['full_name']} ({r['roll_no']}, {r['class_name']}) — Paid: PKR {int(r['paid']):,}")
        return jsonify({"reply": "\n".join(lines)})

    if "unpaid student" in lower:
        if role not in ("super_admin", "principal", "office", "fee_collector"):
            return jsonify({"reply": "Security Policy: Fee records are accessible to Owner, Admin, and Fee Collector."})
        unpaid_rows = db.execute(
            """SELECT s.roll_no, s.full_name, s.class_name, SUM(f.total_payable - f.paid_amount) as bal
               FROM fee_records f JOIN students s ON s.id = f.student_id
               WHERE f.status != 'paid' GROUP BY s.id HAVING bal > 0 ORDER BY bal DESC"""
        ).fetchall()
        lines = [f"⚠️ Unpaid / Partial Students ({len(unpaid_rows)}):"]
        for r in unpaid_rows[:12]:
            lines.append(f"• {r['full_name']} ({r['roll_no']}, {r['class_name']}) — Pending: PKR {int(r['bal']):,}")
        return jsonify({"reply": "\n".join(lines)})

    if ask_att:
        all_classes = [r["class_name"] for r in db.execute("SELECT DISTINCT class_name FROM students WHERE status='active'").fetchall()]
        matched_class = None
        for cls in all_classes:
            cls_l = cls.lower()
            tokens = [t for t in cls_l.replace("(", " ").replace(")", " ").replace("-", " ").split() if len(t) >= 3]
            if cls_l in lower or any(tok in lower for tok in tokens if tok not in ("fsc", "pre", "sem")):
                if "12" in lower and "12" not in cls_l: continue
                if "11" in lower and "11" not in cls_l: continue
                if "medical" in lower and "medical" not in cls_l: continue
                if "engineering" in lower and "engineering" not in cls_l: continue
                if "ics" in lower and "ics" not in cls_l: continue
                if "bscs" in lower and "computer science" not in cls_l: continue
                if "dpt" in lower and "dpt" not in cls_l: continue
                matched_class = cls
                break

        if matched_class:
            att_summary = db.execute(
                """SELECT COUNT(*) as total,
                          SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as present,
                          SUM(CASE WHEN status='Absent' THEN 1 ELSE 0 END) as absent,
                          SUM(CASE WHEN status='Leave' THEN 1 ELSE 0 END) as leave_cnt
                   FROM attendance WHERE class_name = ?""",
                (matched_class,)
            ).fetchone()
            tot = att_summary["total"] or 0
            pres = att_summary["present"] or 0
            ab = att_summary["absent"] or 0
            lv = att_summary["leave_cnt"] or 0
            pct = round((pres / tot) * 100, 1) if tot else 0.0
            absentees = db.execute(
                """SELECT s.roll_no, s.full_name, a.att_date FROM attendance a
                   JOIN students s ON s.id = a.student_id
                   WHERE a.class_name = ? AND a.status = 'Absent'
                   ORDER BY a.att_date DESC LIMIT 5""",
                (matched_class,)
            ).fetchall()
            abs_text = ", ".join(f"{a['full_name']} ({a['roll_no']})" for a in absentees) if absentees else "None"
            return jsonify({
                "reply": (
                    f"📋 Class Attendance — {matched_class}:\n"
                    f"• Attendance Rate: {pct}%\n"
                    f"• Present: {pres} | Absent: {ab} | Leave: {lv} (Total Records: {tot})\n"
                    f"• Recent Absentees: {abs_text}"
                )
            })

    if role == "student" and (ask_fee or ask_res or ask_att or any(k in lower for k in ["my ", "mera", "meri", "apna", "profile", "record"])):
        s = db.execute("SELECT * FROM students WHERE id = ?", (user["student_id"],)).fetchone()
        if s:
            focus = "fee" if ask_fee else ("result" if ask_res else ("attendance" if ask_att else "all"))
            return jsonify({"reply": format_student_full_reply(db, s, focus, role)})

    students = db.execute("SELECT * FROM students").fetchall()
    for s in students:
        name_parts = [p.lower() for p in s["full_name"].split() if len(p) >= 4]
        if s["roll_no"].lower() in lower or s["full_name"].lower() in lower or (len(name_parts) >= 1 and any(p == lower or f" {p} " in f" {lower} " for p in name_parts)):
            if role == "student" and s["id"] != user.get("student_id"):
                return jsonify({"reply": "Privacy Notice: Students can only view their own record. Ask 'My balance', 'My result', or 'My attendance'."})
            if role == "clerk":
                return jsonify({"reply": "Security Policy: Clerk cannot view student directory records. You can view/enter Results in the Results tab."})
            focus = "fee" if (ask_fee or role == "fee_collector") else ("result" if ask_res else ("attendance" if ask_att else "all"))
            return jsonify({"reply": format_student_full_reply(db, s, focus, role)})

    if ask_att:
        overall = db.execute("SELECT COUNT(*) as t, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as p FROM attendance").fetchone()
        pct = round((overall["p"] / overall["t"]) * 100, 1) if overall["t"] else 0.0
        cls_rows = db.execute("SELECT class_name, COUNT(*) as t, SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) as p FROM attendance GROUP BY class_name").fetchall()
        lines = [f"📋 Overall Campus Attendance: {pct}% ({overall['p'] or 0}/{overall['t'] or 0})"]
        for r in cls_rows:
            cp = round((r["p"] / r["t"]) * 100, 1) if r["t"] else 0.0
            lines.append(f"• {r['class_name']}: {cp}%")
        return jsonify({"reply": "\n".join(lines)})

    if ask_fee or any(k in lower for k in ["collection", "collected", "receivable"]):
        if role == "student":
            s = db.execute("SELECT * FROM students WHERE id = ?", (user["student_id"],)).fetchone()
            if s:
                return jsonify({"reply": format_student_full_reply(db, s, "fee", role)})
        if role in ("clerk", "teacher"):
            return jsonify({"reply": "Security Policy: Campus financial details are accessible to Owner, Admin, and Fee Collector."})
        totals = db.execute("SELECT COALESCE(SUM(total_payable),0) as rec, COALESCE(SUM(paid_amount),0) as col FROM fee_records").fetchone()
        rec = int(totals["rec"])
        col = int(totals["col"])
        bal = max(0, rec - col)
        defaulters = db.execute(
            """SELECT s.roll_no, s.full_name, s.class_name,
                      SUM(f.total_payable - f.paid_amount) as balance
               FROM fee_records f JOIN students s ON s.id = f.student_id
               WHERE f.status != 'paid' GROUP BY s.id HAVING balance > 0 ORDER BY balance DESC"""
        ).fetchall()
        lines = [
            f"💰 Campus Financial Summary:\n• Total Receivable: PKR {rec:,}\n• Total Paid/Collected: PKR {col:,}\n• Total Pending Balance: PKR {bal:,}",
            f"⚠️ Fee Defaulters ({len(defaulters)} Students):"
        ]
        for d in defaulters[:8]:
            lines.append(f"• {d['full_name']} ({d['roll_no']}, {d['class_name']}) — Pending: PKR {int(d['balance']):,}")
        return jsonify({"reply": "\n".join(lines)})

    if ask_res:
        if role == "student":
            s = db.execute("SELECT * FROM students WHERE id = ?", (user["student_id"],)).fetchone()
            if s:
                return jsonify({"reply": format_student_full_reply(db, s, "result", role)})
        rows = db.execute(
            """SELECT r.*, s.roll_no, s.full_name, s.class_name FROM results r
               JOIN students s ON s.id = r.student_id ORDER BY r.percentage DESC LIMIT 15"""
        ).fetchall()
        if not rows:
            return jsonify({"reply": "No exam results published yet."})

        subject_hits = []
        for r in rows:
            for i in range(1, 11):
                sname = (r[f"sub{i}_name"] or "").strip()
                if sname and sname.lower() in lower:
                    subject_hits.append(f"• {r['full_name']} ({r['roll_no']}, {r['class_name']}) — {sname}: {int(r[f'sub{i}_obt'])}/{int(r[f'sub{i}_total'])}")
                    break
        if subject_hits:
            return jsonify({"reply": "📊 Subject-Wise Marks Found:\n" + "\n".join(subject_hits[:10])})

        lines = ["📊 Latest Published Exam Results:"]
        for r in rows[:8]:
            lines.append(f"• {r['full_name']} ({r['roll_no']}, {r['class_name']}): {int(r['grand_obtained'])}/{int(r['grand_total'])} ({r['percentage']}% - Grade {r['grade']})")
        return jsonify({"reply": "\n".join(lines)})

    if any(k in lower for k in ["help", "guide", "kaise", "how to", "system", "module", "feature", "role", "access", "permission", "security", "madad"]):
        return jsonify({
            "reply": (
                f"🔐 {settings['college_name']} Security & Roles Guide:\n"
                "• Owner & Admin/Office: Full Access + Settings Security Control.\n"
                "• Fee Collector: Fees ONLY + Dashboard Fee Defaulters + Generate Vouchers + Auto WhatsApp to Father/Student.\n"
                "• Clerk: Test Schedules & Time, Post Events, Enter Results, Add/Edit Teachers with Picture & Assign Lectures (No Student Record modification).\n"
                "• Teacher: One-Time Attendance (locked after save), View/Upload Subject-Wise Marks, View Assigned Lectures, Tests & Events.\n"
                "• Student: View-Only Complete Record (Fees, Exams, Events, Attendance, Teachers) — cannot upload anything.\n\n"
                "💡 Try: 'Fee defaulters', 'Paid students', 'Unpaid students', 'Physics marks', 'Tests', 'Events', 'TCH-01'."
            )
        })

    if any(k in lower for k in ["college", "location", "address", "place", "campus", "kahan", "jga", "jagah", "bank", "account", "session", "phone", "contact"]):
        return jsonify({
            "reply": (
                f"🏫 {settings['college_name']}\n"
                f"• Main Campus: {settings['campus_location']}\n"
                f"• Place / City: {settings.get('campus_place') or '-'}\n"
                f"• Campuses: {settings.get('campuses_list') or settings['campus_location']}\n"
                f"• Contact: {settings['contact_phone']}\n"
                f"• Session: {settings['current_session']}\n"
                f"• Bank: {settings['bank_name']} (A/C: {settings['bank_account_no']})"
            )
        })

    if any(k in lower for k in ["total student", "kitne student", "students count", "strength", "kitny", "classes"]):
        cnt = db.execute("SELECT COUNT(*) FROM students WHERE status = 'active'").fetchone()[0]
        cls_rows = db.execute("SELECT class_name, COUNT(*) as c FROM students WHERE status='active' GROUP BY class_name").fetchall()
        lines = [f"👥 Total Active Students: {cnt}"]
        for r in cls_rows:
            lines.append(f"• {r['class_name']}: {r['c']} students")
        return jsonify({"reply": "\n".join(lines)})

    if any(k in lower for k in ["event", "function", "gala", "expo", "ptm", "program"]):
        evs = db.execute("SELECT * FROM events ORDER BY event_date ASC").fetchall()
        if evs:
            lines = ["📅 Campus Events:"]
            for ev in evs:
                lines.append(f"• {ev['title']} ({ev['event_date']} at {ev['event_time']}, {ev['venue']})\n  {ev['description']}")
            return jsonify({"reply": "\n".join(lines)})
        return jsonify({"reply": "No events are currently scheduled."})

    if any(k in lower for k in ["test", "syllabus", "schedule", "aaj", "date sheet"]):
        tests = db.execute("SELECT * FROM test_schedules ORDER BY test_date ASC").fetchall()
        if tests:
            lines = ["📝 Test Schedules:"]
            for t in tests:
                lines.append(f"• {t['test_date']} | {t['class_name']} - {t['subject']} ({t['start_time']} to {t['end_time']}, {t['room_no']})\n  Syllabus: {t['syllabus']}")
            return jsonify({"reply": "\n".join(lines)})
        return jsonify({"reply": "No tests scheduled yet."})

    for t in db.execute("SELECT * FROM teachers").fetchall():
        last_word = t["full_name"].split()[-1].lower()
        if t["full_name"].lower() in lower or t["emp_code"].lower() in lower or (len(last_word) > 2 and last_word in lower):
            slots = db.execute("SELECT * FROM teacher_timetable WHERE teacher_id = ? AND day_of_week = ? ORDER BY start_time", (t["id"], today_day)).fetchall()
            lines = [f"👨‍🏫 {t['full_name']} ({t['emp_code']}) — {t['main_subject']} | Phone: {t['phone']}\nToday's Lectures ({today_day}):"]
            for sl in slots:
                lines.append(f"• {sl['start_time']} - {sl['end_time']}: {sl['subject']} in {sl['room_no']} ({sl['class_name']})")
            return jsonify({"reply": "\n".join(lines) if slots else f"{t['full_name']} has no lectures scheduled for {today_day}."})

    if any(k in lower for k in ["teacher", "faculty", "professor", "sir", "mam", "lecture", "room"]):
        teachers = db.execute("SELECT emp_code, full_name, main_subject, phone FROM teachers").fetchall()
        lines = ["👨‍🏫 Campus Faculty List (ask by Emp Code or name to check today's room):"]
        for t in teachers:
            lines.append(f"• {t['full_name']} ({t['emp_code']}) — {t['main_subject']}")
        return jsonify({"reply": "\n".join(lines)})

    if "physics" in lower:
        return jsonify({"reply": "🔬 FSc Physics Guide:\n• Newton's 2nd Law: F = ma\n• Vectors: A·B = AB cos(θ), |A×B| = AB sin(θ)\n• Projectile Range: R = (v² sin 2θ) / g"})
    if "chem" in lower:
        return jsonify({"reply": "🧪 Chemistry Guide:\n• Ideal Gas Law: PV = nRT\n• Avogadro Number: 6.022 × 10²³\n• pH = -log[H⁺]"})
    if "bio" in lower:
        return jsonify({"reply": "🧬 Biology Guide:\n• Mitochondria produces ATP via cellular respiration.\n• Glycolysis in cytoplasm yields 2 net ATP."})
    if "math" in lower:
        return jsonify({"reply": "📐 Mathematics Guide:\n• Quadratic: x = [-b ± √(b² - 4ac)] / (2a)\n• d/dx(sin x) = cos x | ∫eˣ dx = eˣ + C"})
    if any(k in lower for k in ["computer", "python", "ai", "database", "sql"]):
        return jsonify({"reply": "💻 Computer Science Guide:\n• Binary Search complexity: O(log n)\n• SQL Relational Joins link tables via Primary & Foreign keys."})

    gemini_key = (settings.get("gemini_api_key") or "").strip()
    if gemini_key:
        try:
            prompt = f"You are the helpful AI assistant for {settings['college_name']} ({settings['campus_location']}, {settings.get('campus_place','')}). User role: {role}. Answer concisely: {msg}"
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}",
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=8,
            )
            if r.ok:
                return jsonify({"reply": r.json()["candidates"][0]["content"]["parts"][0]["text"]})
        except Exception:
            pass

    return jsonify({
        "reply": (
            f"Assalam-o-Alaikum! Main {settings['college_name']} ka Smart AI Assistant hoon.\n"
            "Aap mujhse har cheez pooch sakte hain:\n"
            "• Fee Defaulters / Paid / Unpaid Students ('Fee defaulters', 'Paid students')\n"
            "• Class Attendance ('11th Pre-Medical attendance')\n"
            "• Student Result ya Fee Balance ('MED-24-01' ya 'My balance')\n"
            "• Teachers & Rooms ('TCH-01'), Tests ('Tests'), Events ('Events')\n"
            "• Security & System Roles Guide ('Security roles')"
        )
    })


init_db_and_seed()

if __name__ == "__main__":
    print("College ERP Server Running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)