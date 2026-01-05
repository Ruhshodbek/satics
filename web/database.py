import sqlite3
from werkzeug.security import generate_password_hash

DB_NAME = "students.db"

# -------------------- DATABASE CONNECTION --------------------
def get_db_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

# -------------------- INIT DATABASE --------------------
def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    # ---------------- STUDENTS TABLE ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS students (
        student_id TEXT PRIMARY KEY,
        meta_id INTEGER,
        university_name TEXT,
        full_name TEXT,
        short_name TEXT,
        first_name TEXT,
        second_name TEXT,
        third_name TEXT,
        gender TEXT,
        birth_date INTEGER,
        image TEXT,
        image_full TEXT,
        avg_gpa REAL,
        avg_grade REAL,
        total_credit INTEGER,
        country TEXT,
        province TEXT,
        district TEXT,
        education_form TEXT,
        education_type TEXT,
        payment_form TEXT,
        student_type TEXT,
        social_category TEXT,
        accommodation TEXT,
        department TEXT,
        department_id INTEGER,
        specialty TEXT,
        specialty_id INTEGER,
        group_name TEXT,
        group_id INTEGER,
        level TEXT,
        semester TEXT,
        year TEXT,
        year_of_enter INTEGER,
        is_graduate INTEGER,
        created_at INTEGER,
        updated_at INTEGER,
        email TEXT
    )
    """)

    # ---------------- USERS TABLE ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password TEXT,
        role TEXT
    )
    """)

    # ---------------- SETTINGS TABLE ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value INTEGER
    )
    """)

    # ---------------- FACULTY ORDER TABLE ----------------
    cur.execute("""
    CREATE TABLE IF NOT EXISTS faculty_order (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        position INTEGER
    )
    """)

    # ---------------- DEFAULT USERS ----------------
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users VALUES (?,?,?)",
            ("admin", generate_password_hash("123"), "admin")
        )
        cur.execute(
            "INSERT INTO users VALUES (?,?,?)",
            ("user", generate_password_hash("111"), "viewer")
        )

    # ---------------- DEFAULT SETTINGS ----------------
    cur.execute("SELECT COUNT(*) FROM settings")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO settings VALUES (?,?)",
            [
                ("sync_enabled", 1),
                ("excel_enabled", 1)
            ]
        )

    conn.commit()
    conn.close()

# -------------------- STUDENTS DATA --------------------
def clear_students_by_year(year):
    """Berilgan yildagi talabalarni tozalash"""
    conn = get_db_connection()
    conn.execute("DELETE FROM students WHERE year = ?", (year,))
    conn.commit()
    conn.close()

def save_to_db(students_json):
    """Talabalar JSON ni DB ga yozish"""
    conn = get_db_connection()
    cur = conn.cursor()
    data = []

    for s in students_json:
        year_raw = s.get("educationYear", {}).get("name", "")
        year = year_raw.split("/")[0] if year_raw else ""

        data.append((
            str(s.get("student_id_number", "")),
            s.get("meta_id", 0),
            s.get("university", {}).get("name", ""),
            s.get("full_name", ""),
            s.get("short_name", ""),
            s.get("first_name", ""),
            s.get("second_name", ""),
            s.get("third_name", ""),
            s.get("gender", {}).get("name", ""),
            s.get("birth_date", 0),
            s.get("image", ""),
            s.get("image_full", ""),
            float(s.get("avg_gpa", 0.0)),
            float(s.get("avg_grade", 0.0)),
            s.get("total_credit", 0),
            s.get("country", {}).get("name", ""),
            s.get("province", {}).get("name", ""),
            s.get("district", {}).get("name", ""),
            s.get("educationForm", {}).get("name", ""),
            s.get("educationType", {}).get("name", ""),
            s.get("paymentForm", {}).get("name", ""),
            s.get("studentType", {}).get("name", ""),
            s.get("socialCategory", {}).get("name", ""),
            s.get("accommodation", {}).get("name", ""),
            s.get("department", {}).get("name", ""),
            s.get("department", {}).get("id", 0),
            s.get("specialty", {}).get("name", ""),
            s.get("specialty", {}).get("id", 0),
            s.get("group", {}).get("name", ""),
            s.get("group", {}).get("id", 0),
            s.get("level", {}).get("name", ""),
            s.get("semester", {}).get("name", ""),
            year,
            s.get("year_of_enter", 0),
            int(s.get("is_graduate", False)),
            s.get("created_at", 0),
            s.get("updated_at", 0),
            s.get("email", "")
        ))

    # DB ga yozish (columnlar jadval bilan mos)
    cur.executemany("""
        INSERT INTO students VALUES (
            ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
        )
        ON CONFLICT(student_id) DO UPDATE SET
            meta_id=excluded.meta_id,
            university_name=excluded.university_name,
            full_name=excluded.full_name,
            short_name=excluded.short_name,
            first_name=excluded.first_name,
            second_name=excluded.second_name,
            third_name=excluded.third_name,
            gender=excluded.gender,
            birth_date=excluded.birth_date,
            image=excluded.image,
            image_full=excluded.image_full,
            avg_gpa=excluded.avg_gpa,
            avg_grade=excluded.avg_grade,
            total_credit=excluded.total_credit,
            country=excluded.country,
            province=excluded.province,
            district=excluded.district,
            education_form=excluded.education_form,
            education_type=excluded.education_type,
            payment_form=excluded.payment_form,
            student_type=excluded.student_type,
            social_category=excluded.social_category,
            accommodation=excluded.accommodation,
            department=excluded.department,
            department_id=excluded.department_id,
            specialty=excluded.specialty,
            specialty_id=excluded.specialty_id,
            group_name=excluded.group_name,
            group_id=excluded.group_id,
            level=excluded.level,
            semester=excluded.semester,
            year=excluded.year,
            year_of_enter=excluded.year_of_enter,
            is_graduate=excluded.is_graduate,
            created_at=excluded.created_at,
            updated_at=excluded.updated_at,
            email=excluded.email
    """, data)

    conn.commit()
    conn.close()

# -------------------- SETTINGS --------------------
def get_settings():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM settings").fetchall()
    conn.close()
    return {row["key"]: row["value"] for row in rows}

def toggle_setting(key):
    conn = get_db_connection()
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row:
        new_val = 0 if row["value"] == 1 else 1
        conn.execute("UPDATE settings SET value = ? WHERE key = ?", (new_val, key))
        conn.commit()
    conn.close()

# -------------------- FACULTY ORDER --------------------
def get_faculty_order():
    conn = get_db_connection()
    rows = conn.execute("SELECT name FROM faculty_order ORDER BY position ASC").fetchall()
    conn.close()
    return [r["name"] for r in rows]

def save_faculty_order(order_list):
    conn = get_db_connection()
    conn.execute("DELETE FROM faculty_order")
    for idx, name in enumerate(order_list):
        conn.execute("INSERT INTO faculty_order (name, position) VALUES (?,?)", (name, idx))
    conn.commit()
    conn.close()

# -------------------- INIT --------------------
if __name__ == "__main__":
    init_db()
    print("✅ Database initialized successfully!")
