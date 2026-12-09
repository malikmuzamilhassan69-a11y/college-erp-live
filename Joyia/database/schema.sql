PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    college_name TEXT NOT NULL DEFAULT 'Apex Horizon College',
    college_logo_url TEXT DEFAULT '',
    current_session TEXT NOT NULL DEFAULT '2025-2026',
    default_fine_percent REAL NOT NULL DEFAULT 5.0,
    whatsapp_api_url TEXT DEFAULT '',
    whatsapp_api_token TEXT DEFAULT '',
    gemini_api_key TEXT DEFAULT '',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('super_admin', 'fee_collector', 'clerk', 'office', 'student')),
    student_id INTEGER DEFAULT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    roll_no TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    father_name TEXT NOT NULL,
    class_name TEXT NOT NULL,
    section TEXT NOT NULL DEFAULT 'A',
    session TEXT NOT NULL DEFAULT '2025-2026',
    phone TEXT NOT NULL,
    parent_whatsapp TEXT NOT NULL,
    email TEXT DEFAULT '',
    address TEXT DEFAULT '',
    admission_date DATE NOT NULL,
    tuition_fee REAL NOT NULL DEFAULT 0,
    other_charges_label TEXT DEFAULT 'Lab, Library & ID Card',
    other_charges REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fee_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    month_title TEXT NOT NULL,
    tuition_amount REAL NOT NULL DEFAULT 0,
    other_charges REAL NOT NULL DEFAULT 0,
    other_charges_note TEXT DEFAULT '',
    fine_enabled INTEGER NOT NULL DEFAULT 0,
    fine_percent REAL NOT NULL DEFAULT 0,
    fine_amount REAL NOT NULL DEFAULT 0,
    fine_reason TEXT DEFAULT '',
    total_payable REAL NOT NULL DEFAULT 0,
    paid_amount REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'unpaid' CHECK(status IN ('paid', 'partial', 'unpaid')),
    due_date DATE,
    paid_date DATE,
    receipt_no TEXT DEFAULT '',
    collected_by TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fee_payments_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fee_record_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    amount_paid REAL NOT NULL,
    payment_date DATE NOT NULL,
    receipt_no TEXT NOT NULL,
    collected_by TEXT NOT NULL,
    note TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (fee_record_id) REFERENCES fee_records(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    qualification TEXT NOT NULL,
    department TEXT NOT NULL,
    main_subject TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT DEFAULT '',
    joining_date DATE,
    salary REAL NOT NULL DEFAULT 0,
    bio TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS teacher_timetable (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    teacher_id INTEGER NOT NULL,
    day_of_week TEXT NOT NULL CHECK(day_of_week IN ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    subject TEXT NOT NULL,
    class_name TEXT NOT NULL,
    room_no TEXT NOT NULL,
    FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    class_name TEXT NOT NULL,
    att_date DATE NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Present', 'Absent', 'Leave')),
    marked_by TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, att_date),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance_locks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_name TEXT NOT NULL,
    att_date DATE NOT NULL,
    locked_by TEXT NOT NULL,
    locked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(class_name, att_date)
);

CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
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
    grand_total REAL NOT NULL DEFAULT 0,
    grand_obtained REAL NOT NULL DEFAULT 0,
    percentage REAL NOT NULL DEFAULT 0,
    grade TEXT NOT NULL DEFAULT 'N/A',
    whatsapp_status TEXT DEFAULT 'Ready',
    whatsapp_link TEXT DEFAULT '',
    entered_by TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS whatsapp_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    parent_phone TEXT NOT NULL,
    message_text TEXT NOT NULL,
    wa_link TEXT NOT NULL,
    delivery_mode TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS test_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_name TEXT NOT NULL,
    subject TEXT NOT NULL,
    syllabus TEXT NOT NULL,
    test_date DATE NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    room_no TEXT DEFAULT 'Exam Hall 1',
    created_by TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    event_date DATE NOT NULL,
    event_time TEXT DEFAULT '10:00 AM',
    venue TEXT DEFAULT 'Main Auditorium',
    description TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO settings (id, college_name, college_logo_url, current_session, default_fine_percent)
VALUES (1, 'Apex Horizon College of Science & IT', '', '2025-2026', 5.0);