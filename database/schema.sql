PRAGMA foreign_keys = ON;

-- 1. College Settings, Branding, Integrations & Security Policies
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

-- 2. System Users & Role-Based Access Control (super_admin, office, principal, fee_collector, clerk, teacher, student)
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

-- 3. Students Directory & Portal Credentials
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

-- 4. Fee Vouchers & Balances (3-Part Bank Challan)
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

-- 5. Fee Payment Receipts Audit Log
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

-- 6. Teachers / Faculty Profiles (with Photo & Portal Password)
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

-- 7. Teacher Assigned Lecture Timetable & Room Slots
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

-- 8. Class Attendance (Unique per Student + Date; Locked after first Teacher Save)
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

-- 9. Exam Results (10 Flexible Subject Columns + WhatsApp Alert Status)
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

-- 10. Class Test Schedules & Timings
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

-- 11. Campus Upcoming Events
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

-- Performance Indexes
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_students_roll ON students(roll_no);
CREATE INDEX IF NOT EXISTS idx_students_class ON students(class_name);
CREATE INDEX IF NOT EXISTS idx_fees_student_status ON fee_records(student_id, status);
CREATE INDEX IF NOT EXISTS idx_fee_logs_student ON fee_payments_log(student_id);
CREATE INDEX IF NOT EXISTS idx_att_class_date ON attendance(class_name, att_date);
CREATE INDEX IF NOT EXISTS idx_results_student ON results(student_id);
CREATE INDEX IF NOT EXISTS idx_tt_teacher_day ON teacher_timetable(teacher_id, day_of_week);
CREATE INDEX IF NOT EXISTS idx_tests_date ON test_schedules(test_date);
CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date);

-- Default College & Security Configuration Row
INSERT OR IGNORE INTO settings (
    id, college_name, campus_location, campus_place, campuses_list,
    contact_phone, bank_name, bank_account_no, college_logo_url,
    current_session, default_fine_percent,
    teacher_lock_attendance, collector_fees_only, clerk_restrict_students, student_read_only
) VALUES (
    1,
    'Punjab College of Sciences',
    'Main Campus',
    'Gulgasht Colony, Multan',
    'Main Campus (Gulgasht), City Campus (Bosan Road)',
    '0300-1234567',
    'Habib Bank Limited (HBL)',
    '00427901234503',
    'https://cdn-icons-png.flaticon.com/512/2997/2997295.png',
    '2025-2026',
    5.0,
    1, 1, 1, 1
);