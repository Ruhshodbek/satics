import asyncio
import pandas as pd
import json
from datetime import datetime
from flask import Flask, render_template, request, Response, send_file, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash # Shifrlash kutubxonalari

from database import init_db, get_db_connection, get_settings, toggle_setting, get_faculty_order, save_faculty_order
from scraper import get_all_data_stream
from reports import generate_excel

app = Flask(__name__)
app.secret_key = "hemis_secure_2026_key"
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
app.config['TEMPLATES_AUTO_RELOAD'] = True

# KESHNI TO‘SIB QO‘YISH (Brauzer eski ma'lumotlarni ko'rsatmasligi uchun)
@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

# LOGIN MANAGER SOZLAMALARI
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id, role):
        self.id = id
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    user_data = conn.execute("SELECT * FROM users WHERE username = ?", (user_id,)).fetchone()
    conn.close()
    if user_data:
        return User(user_data['username'], user_data['role'])
    return None

# Timestampni o'qiladigan sanaga aylantirish filteri
@app.template_filter('datetimeformat')
def datetimeformat(value):
    if not value: return ""
    try:
        return datetime.fromtimestamp(int(value)).strftime("%d-%m-%Y")
    except Exception:
        return str(value)

# -------------------- ADMIN: FOYDALANUVCHILARNI BOSHQARISH --------------------
@app.route('/admin/users', methods=['GET', 'POST'])
@login_required
def manage_users():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    if request.method == 'POST':
        u = request.form.get('username')
        p = request.form.get('password')
        r = request.form.get('role')
        try:
            # generate_password_hash parolni shifrlab bazaga yozadi
            conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                         (u, generate_password_hash(p), r))
            conn.commit()
            flash(f"Foydalanuvchi {u} muvaffaqiyatli qo'shildi", "success")
        except Exception as e:
            print(f"User qo'shishda xato: {e}")
            flash("Xato: Bunday foydalanuvchi mavjud yoki ma'lumotlar noto'g'ri", "danger")
            
    users = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    return render_template('users.html', users=users)

@app.route('/admin/delete_user/<username>')
@login_required
def delete_user(username):
    if current_user.role == 'admin' and username != 'admin':
        conn = get_db_connection()
        conn.execute("DELETE FROM users WHERE username = ?", (username,))
        conn.commit()
        conn.close()
        flash("Foydalanuvchi o'chirildi", "info")
    return redirect(url_for('manage_users'))

@app.route('/admin/toggle/<key>')
@login_required
def toggle_btn(key):
    if current_user.role == 'admin':
        toggle_setting(key)
    return redirect(url_for('index'))

# -------------------- FAKULTETLAR TARTIBINI SAQLASH (Drag-and-Drop) --------------------
@app.route('/admin/save_faculty_order', methods=['POST'])
@login_required
def save_faculty_order_route():
    if current_user.role != 'admin':
        return jsonify({"success": False, "msg": "Ruxsat yo'q"})
    data = request.get_json()
    order = data.get('order', [])
    try:
        save_faculty_order(order)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})

# -------------------- DASHBOARD (ASOSIY SAHIFA) --------------------
@app.route('/')
@login_required
def index():
    settings = get_settings()
    conn = get_db_connection()
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        df = pd.read_sql_query("SELECT * FROM students", conn)
    except:
        df = pd.DataFrame()
    finally:
        conn.close()

    if df.empty:
        return render_template('index.html', report_data={}, years=[], selected_year="", 
                               all_courses=[], global_stats={'total':0, 'male':0, 'female':0, 'grant':0, 'contract':0}, settings=settings)

    all_years = sorted(df['year'].unique(), reverse=True)
    selected_year = request.args.get('year', all_years[0])
    df_f = df[df['year'] == selected_year]

    # Umumiy statistika
    stats = {
        'total': len(df_f),
        'male': int((df_f['gender'] == 'Erkak').sum()),
        'female': int((df_f['gender'] == 'Ayol').sum()),
        'grant': int(df_f['payment_form'].str.contains('grant', case=False, na=False).sum()),
        'contract': int((~df_f['payment_form'].str.contains('grant', case=False, na=False)).sum())
    }

    all_courses = sorted(df_f['level'].unique())
    report_data = {}
    
    # Ma'lumotlarni fakultet va ta'lim shakli bo'yicha guruhlash
    for fak in df_f['department'].unique():
        report_data[fak] = {}
        fak_df = df_f[df_f['department'] == fak]
        for shakl in fak_df['education_form'].unique():
            shakl_df = fak_df[fak_df['education_form'] == shakl]
            report_data[fak][shakl] = {}
            for kurs in all_courses:
                k_df = shakl_df[shakl_df['level'] == kurs]
                if not k_df.empty:
                    report_data[fak][shakl][kurs] = k_df.groupby('group_name').agg(
                        jami=('student_id', 'count'),
                        g_jami=('payment_form', lambda x: x.str.contains('grant', case=False).sum()),
                        k_jami=('payment_form', lambda x: (~x.str.contains('grant', case=False)).sum()),
                        u_q=('gender', lambda x: (x == 'Ayol').sum()),
                        u_o=('gender', lambda x: (x == 'Erkak').sum())
                    ).reset_index().to_dict('records')

    # FAKULTETLARNI SAQLANGAN TARTIB BO'YICHA SARALASH
    faculty_order = get_faculty_order()
    if faculty_order:
        ordered_data = {}
        # 1. Avval saqlangan tartib bo'yicha qo'shamiz
        for f in faculty_order:
            if f in report_data:
                ordered_data[f] = report_data[f]
        # 2. Agar yangi (tartibda yo'q) fakultet bo'lsa, ularni oxiriga qo'shamiz
        for f in report_data:
            if f not in ordered_data:
                ordered_data[f] = report_data[f]
        report_data = ordered_data

    return render_template('index.html', report_data=report_data, years=all_years, 
                           selected_year=selected_year, global_stats=stats, 
                           all_courses=all_courses, settings=settings)

# -------------------- GURUH TAFSILOTLARI --------------------
@app.route('/group/<group_name>')
@login_required
def group_detail(group_name):
    p_type, gender = request.args.get('type'), request.args.get('gender')
    conn = get_db_connection()
    query, params = "SELECT * FROM students WHERE group_name = ?", [group_name]
    if p_type == 'grant': query += " AND payment_form LIKE '%grant%'"
    elif p_type == 'contract': query += " AND payment_form NOT LIKE '%grant%'"
    if gender:
        query += " AND gender = ?"
        params.append(gender)
    students = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('group_detail.html', students=students, group_name=group_name)

# -------------------- SINXRONIZATSIYA (HEMIS DAN MA'LUMOT OLISH) --------------------
@app.route('/sync-stream')
@login_required
def sync_stream():
    settings = get_settings()
    if current_user.role != 'admin' and not settings.get('sync_enabled'):
        return "Taqiqlangan", 403
        
    def generate():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        gen = get_all_data_stream()
        try:
            while True:
                message = loop.run_until_complete(gen.__anext__())
                yield f"data: {message}\n\n"
        except StopAsyncIteration:
            conn = get_db_connection()
            df = pd.read_sql_query("SELECT * FROM students", conn)
            conn.close()
            if not df.empty:
                last_year = sorted(df['year'].unique())[-1]
                df_f = df[df['year'] == last_year]
                final_data = {
                    "completed": True,
                    "total": len(df_f),
                    "grant": int(df_f['payment_form'].str.contains('grant', case=False, na=False).sum()),
                    "contract": int((~df_f['payment_form'].str.contains('grant', case=False, na=False)).sum()),
                    "male": int((df_f['gender'] == 'Erkak').sum()),
                    "female": int((df_f['gender'] == 'Ayol').sum())
                }
                yield f"data: {json.dumps(final_data)}\n\n"
        finally:
            loop.close()
    return Response(generate(), mimetype='text/event-stream')

# -------------------- LOGIN / LOGOUT --------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u, p = request.form.get('username'), request.form.get('password')
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
        conn.close()
        # check_password_hash kiritilgan parolni bazadagi shifrlangan parolga solishtiradi
        if user and check_password_hash(user['password'], p):
            login_user(User(user['username'], user['role']))
            return redirect(url_for('index'))
        flash('Login yoki parol xato!', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

# -------------------- EXPORT (TARTIBLANGAN EXCEL) --------------------
@app.route('/export')
@login_required
def export():
    year = request.args.get('year')
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM students WHERE year = ?", conn, params=(year,))
    conn.close()

    if df.empty:
        flash("Eksport qilish uchun ma'lumot topilmadi", "warning")
        return redirect(url_for('index'))

    # EXCELDA FAKULTETLARNI TARTIBLASH
    faculty_order = get_faculty_order()
    if faculty_order:
        existing_faculties = df['department'].unique()
        # Saqlangan tartib bo'yicha ro'yxat tuzamiz
        full_order = [f for f in faculty_order if f in existing_faculties]
        # Tartibda yo'q fakultetlarni oxiriga qo'shamiz
        remaining = [f for f in existing_faculties if f not in full_order]
        final_order = full_order + remaining

        # Pandas Categorical orqali tartibni majburiy o'rnatamiz
        df['department'] = pd.Categorical(df['department'], categories=final_order, ordered=True)
        df = df.sort_values('department')

    filename = f"Talabalar_{year}.xlsx"
    generate_excel(df, filename, year)
    return send_file(filename, as_attachment=True)

# -------------------- TALABA SHAXSIY PROFILI --------------------
@app.route('/student/<student_id>')
@login_required
def student_detail(student_id):
    conn = get_db_connection()
    student = conn.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
    conn.close()

    if not student:
        flash("Talaba topilmadi!", "warning")
        return redirect(url_for('index'))

    return render_template('student_detail.html', student=student)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)