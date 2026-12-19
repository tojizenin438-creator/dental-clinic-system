
import os
from functools import wraps
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pymysql
from pymysql.cursors import DictCursor
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, session, g, abort
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "replace-this-secret-key")

DB = dict(
    host=os.getenv("DB_HOST", "127.0.0.1"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "dental_clinic_db"),
    charset="utf8mb4",
    cursorclass=DictCursor,
    autocommit=False
)


def dbconn():
    if "db" not in g:
        g.db = pymysql.connect(**DB)
    return g.db


def init_db():
    """Create tables from schema.sql if missing; optionally seed first admin."""
    try:
        path = os.path.join(os.path.dirname(__file__), "schema.sql")
        with open(path, encoding="utf-8") as f:
            lines = [l for l in f if not l.strip().upper().startswith(("CREATE DATABASE", "USE "))]
        statements = [x.strip() for x in "".join(lines).split(";") if x.strip()]
        conn = pymysql.connect(**DB)
        try:
            with conn.cursor() as cur:
                for st in statements:
                    cur.execute(st)
                admin_user = os.getenv("ADMIN_USERNAME")
                admin_pass = os.getenv("ADMIN_PASSWORD")
                if admin_user and admin_pass:
                    admin_user = admin_user.strip()
                    cur.execute("SELECT id FROM users WHERE username=%s", (admin_user,))
                    row = cur.fetchone()
                    pw_hash = generate_password_hash(admin_pass)
                    if row:
                        cur.execute(
                            "UPDATE users SET password_hash=%s, role='Admin', is_active=1 WHERE id=%s",
                            (pw_hash, row["id"]))
                    else:
                        cur.execute(
                            "INSERT INTO users(username,password_hash,full_name,role) VALUES(%s,%s,%s,'Admin')",
                            (admin_user, pw_hash, "Administrator"))
                    app.logger.info("Admin account '%s' ensured from ADMIN_* variables", admin_user)
                else:
                    app.logger.warning("ADMIN_USERNAME/ADMIN_PASSWORD not set; no admin seeded")
            conn.commit()
        finally:
            conn.close()
    except Exception:
        app.logger.exception("init_db failed")


init_db()


@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def roles(*allowed):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if allowed and session.get("role") not in allowed:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return deco


def current_user():
    return {
        "id": session.get("user_id"),
        "name": session.get("full_name"),
        "role": session.get("role")
    }


@app.route("/")
def index():
    return redirect(url_for("dashboard" if session.get("user_id") else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        try:
            with dbconn().cursor() as cur:
                cur.execute(
                    "SELECT * FROM users WHERE username=%s AND is_active=1",
                    (username,)
                )
                user = cur.fetchone()

            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session.update(
                    user_id=user["id"],
                    username=user["username"],
                    full_name=user["full_name"],
                    role=user["role"]
                )
                return redirect(url_for("dashboard"))

            flash("Invalid username or password.", "danger")

        except pymysql.MySQLError:
            app.logger.exception("Login database error")
            flash("Cannot connect to MySQL. Check your database settings.", "danger")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not username or not password or not confirm_password:
            flash("Please complete all fields.", "danger")

        elif len(full_name) > 120 or len(username) > 60:
            flash("Full name or username is too long.", "danger")

        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")

        elif password != confirm_password:
            flash("Passwords do not match.", "danger")

        else:
            conn = dbconn()

            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO users
                        (username, password_hash, full_name, role)
                        VALUES (%s, %s, %s, 'Receptionist')""",
                        (
                            username,
                            generate_password_hash(password),
                            full_name
                        )
                    )

                conn.commit()
                flash("Account created successfully. You can now sign in.", "success")
                return redirect(url_for("login"))

            except pymysql.err.IntegrityError:
                conn.rollback()
                flash("That username is already taken. Please choose another.", "danger")

            except pymysql.MySQLError:
                conn.rollback()
                app.logger.exception("Registration database error")
                flash("Could not create the account. Check the MySQL connection and try again.", "danger")

    return render_template("register.html")


@app.route("/staff", methods=["GET", "POST"])
@roles("Admin")
def staff():
    conn = dbconn()
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "Dentist")
        if role not in ("Dentist", "Receptionist"):
            role = "Dentist"
        if not full_name or not username or len(password) < 8:
            flash("Name, username and a password of at least 8 characters are required.", "danger")
        elif len(full_name) > 120 or len(username) > 60:
            flash("Full name or username is too long.", "danger")
        else:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO users(username,password_hash,full_name,role) VALUES(%s,%s,%s,%s)",
                        (username, generate_password_hash(password), full_name, role))
                conn.commit()
                flash(f"{role} account created for {full_name}.", "success")
            except pymysql.err.IntegrityError:
                conn.rollback()
                flash("That username is already taken.", "danger")
            except pymysql.MySQLError:
                conn.rollback()
                app.logger.exception("Staff create error")
                flash("Could not create the account.", "danger")
        return redirect(url_for("staff"))
    with conn.cursor() as cur:
        cur.execute("SELECT id,username,full_name,role,is_active FROM users ORDER BY role,full_name")
        users = cur.fetchall()
    return render_template("staff.html", users=users, title="Staff")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@roles("Admin", "Dentist", "Receptionist")
def dashboard():
    conn = dbconn()

    with conn.cursor() as c:
        c.execute("SELECT COUNT(*) total FROM patients")
        patient_count = c.fetchone()["total"]

        c.execute(
            """SELECT COUNT(*) total FROM appointments
            WHERE appointment_date=CURDATE()
            AND status NOT IN ('Cancelled','No-show')"""
        )
        today_count = c.fetchone()["total"]

        c.execute(
            """SELECT COUNT(*) total FROM appointments
            WHERE status IN ('Scheduled','Confirmed')
            AND appointment_date>=CURDATE()"""
        )
        upcoming = c.fetchone()["total"]

        c.execute(
            """SELECT COALESCE(SUM(amount),0) total FROM payments
            WHERE DATE(payment_date)=CURDATE()"""
        )
        collection = c.fetchone()["total"]

        c.execute(
            """SELECT a.*,p.first_name,p.last_name,u.full_name dentist_name
            FROM appointments a
            JOIN patients p ON p.id=a.patient_id
            LEFT JOIN users u ON u.id=a.dentist_id
            WHERE a.appointment_date>=CURDATE()
            AND a.status NOT IN ('Cancelled','No-show')
            ORDER BY a.appointment_date,a.appointment_time
            LIMIT 8"""
        )
        appts = c.fetchall()

    return render_template(
        "dashboard.html",
        patient_count=patient_count,
        today_count=today_count,
        upcoming=upcoming,
        collection=collection,
        appointments=appts,
        today=date.today().strftime("%B %d, %Y")
    )


@app.route("/patients", methods=["GET", "POST"])
@roles("Admin", "Dentist", "Receptionist")
def patients():
    conn = dbconn()

    if request.method == "POST":
        vals = (
            request.form.get("first_name", "").strip(),
            request.form.get("last_name", "").strip(),
            request.form.get("birth_date") or None,
            request.form.get("gender") or None,
            request.form.get("phone", "").strip(),
            request.form.get("email", "").strip(),
            request.form.get("address", "").strip(),
            request.form.get("medical_alerts", "").strip()
        )

        if not vals[0] or not vals[1]:
            flash("First name and last name are required.", "danger")

        else:
            try:
                with conn.cursor() as c:
                    c.execute(
                        """INSERT INTO patients
                        (first_name,last_name,birth_date,gender,phone,email,address,medical_alerts)
                        VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                        vals
                    )
                    pid = c.lastrowid
                    c.execute(
                        "UPDATE patients SET patient_code=%s WHERE id=%s",
                        (f"DC-{pid:05d}", pid)
                    )

                conn.commit()
                flash("Patient successfully added.", "success")

            except pymysql.MySQLError:
                conn.rollback()
                app.logger.exception("Patient save failed")
                flash("Could not save patient. Check the details.", "danger")

        return redirect(url_for("patients"))

    q = request.args.get("q", "").strip()

    with conn.cursor() as c:
        if q:
            like = f"%{q}%"
            c.execute(
                """SELECT * FROM patients
                WHERE first_name LIKE %s OR last_name LIKE %s
                OR phone LIKE %s OR patient_code LIKE %s
                ORDER BY created_at DESC""",
                (like, like, like, like)
            )
        else:
            c.execute("SELECT * FROM patients ORDER BY created_at DESC")

        rows = c.fetchall()

    return render_template("patients.html", patients=rows, q=q)


@app.route("/patients/<int:pid>")
@roles("Admin", "Dentist", "Receptionist")
def patient_detail(pid):
    with dbconn().cursor() as c:
        c.execute("SELECT * FROM patients WHERE id=%s", (pid,))
        patient = c.fetchone()

        if not patient:
            abort(404)

        c.execute(
            """SELECT a.*,u.full_name dentist_name
            FROM appointments a
            LEFT JOIN users u ON u.id=a.dentist_id
            WHERE a.patient_id=%s
            ORDER BY a.appointment_date DESC,a.appointment_time DESC""",
            (pid,)
        )
        appts = c.fetchall()

        c.execute(
            "SELECT * FROM prescriptions WHERE patient_id=%s ORDER BY prescribed_at DESC",
            (pid,)
        )
        rx = c.fetchall()

        c.execute(
            "SELECT * FROM payments WHERE patient_id=%s ORDER BY payment_date DESC",
            (pid,)
        )
        pays = c.fetchall()

        c.execute(
            "SELECT * FROM dental_chart WHERE patient_id=%s ORDER BY tooth_number",
            (pid,)
        )
        chart = c.fetchall()

    return render_template(
        "patient_history.html",
        patient=patient,
        appointments=appts,
        prescriptions=rx,
        payments=pays,
        chart=chart
    )


@app.route("/appointments", methods=["GET", "POST"])
@roles("Admin", "Dentist", "Receptionist")
def appointments():
    conn = dbconn()

    if request.method == "POST":
        pid = request.form.get("patient_id", type=int)
        dentist = request.form.get("dentist_id", type=int) or None
        dt = request.form.get("appointment_date")
        tm = request.form.get("appointment_time")

        if not pid or not dt or not tm:
            flash("Patient, date, and time are required.", "danger")

        else:
            try:
                with conn.cursor() as c:
                    c.execute(
                        """INSERT INTO appointments
                        (patient_id,appointment_date,appointment_time,dentist_id,reason)
                        VALUES(%s,%s,%s,%s,%s)""",
                        (
                            pid,
                            dt,
                            tm,
                            dentist,
                            request.form.get("reason", "").strip()
                        )
                    )

                conn.commit()
                flash("Appointment scheduled.", "success")

            except pymysql.MySQLError:
                conn.rollback()
                flash("Could not save appointment. Check patient and dentist.", "danger")

        return redirect(url_for("appointments"))

    with conn.cursor() as c:
        c.execute(
            "SELECT id,first_name,last_name FROM patients ORDER BY last_name,first_name"
        )
        plist = c.fetchall()

        c.execute(
            """SELECT id,full_name FROM users
            WHERE role='Dentist' AND is_active=1
            ORDER BY full_name"""
        )
        dentists = c.fetchall()

        c.execute(
            """SELECT a.*,p.first_name,p.last_name,u.full_name dentist_name
            FROM appointments a
            JOIN patients p ON p.id=a.patient_id
            LEFT JOIN users u ON u.id=a.dentist_id
            ORDER BY a.appointment_date DESC,a.appointment_time DESC
            LIMIT 200"""
        )
        rows = c.fetchall()

    return render_template(
        "appointments.html",
        patients=plist,
        dentists=dentists,
        appointments=rows
    )


@app.route("/appointments/<int:aid>/status", methods=["POST"])
@roles("Admin", "Dentist", "Receptionist")
def appointment_status(aid):
    status = request.form.get("status")

    if status not in {"Scheduled", "Confirmed", "Completed", "Cancelled", "No-show"}:
        flash("Invalid status.", "danger")

    else:
        with dbconn().cursor() as c:
            c.execute(
                "UPDATE appointments SET status=%s WHERE id=%s",
                (status, aid)
            )

        dbconn().commit()
        flash("Appointment updated.", "success")

    return redirect(url_for("appointments"))


@app.route("/chart/<int:pid>", methods=["GET", "POST"])
@roles("Admin", "Dentist")
def dental_chart(pid):
    conn = dbconn()

    with conn.cursor() as c:
        c.execute("SELECT * FROM patients WHERE id=%s", (pid,))
        patient = c.fetchone()

    if not patient:
        abort(404)

    if request.method == "POST":
        tooth = request.form.get("tooth_number", type=int)
        condition = request.form.get("condition_text", "").strip()
        notes = request.form.get("notes", "").strip()

        if not tooth or tooth < 1 or tooth > 32 or not condition:
            flash("Choose a valid tooth (1–32) and enter a condition.", "danger")

        else:
            with conn.cursor() as c:
                c.execute(
                    """INSERT INTO dental_chart
                    (patient_id,tooth_number,condition_text,notes,updated_by)
                    VALUES(%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE
                    condition_text=VALUES(condition_text),
                    notes=VALUES(notes),
                    updated_by=VALUES(updated_by)""",
                    (pid, tooth, condition, notes, session["user_id"])
                )

            conn.commit()
            flash("Dental chart saved.", "success")

        return redirect(url_for("dental_chart", pid=pid))

    with conn.cursor() as c:
        c.execute(
            "SELECT * FROM dental_chart WHERE patient_id=%s ORDER BY tooth_number",
            (pid,)
        )
        chart = c.fetchall()

    chart_map = {r["tooth_number"]: r for r in chart}

    return render_template(
        "dental_chart.html",
        patient=patient,
        chart=chart,
        chart_map=chart_map
    )


@app.route("/prescriptions", methods=["GET", "POST"])
@roles("Admin", "Dentist")
def prescriptions():
    conn = dbconn()

    if request.method == "POST":
        pid = request.form.get("patient_id", type=int)
        medication = request.form.get("medication", "").strip()
        dosage = request.form.get("dosage", "").strip()
        frequency = request.form.get("frequency", "").strip()
        duration = request.form.get("duration", "").strip()
        instructions = request.form.get("instructions", "").strip()

        if not pid or not medication or not dosage or not frequency:
            flash("Patient, medicine, dosage, and frequency are required.", "danger")

        else:
            with conn.cursor() as c:
                c.execute(
                    """INSERT INTO prescriptions
                    (patient_id,dentist_id,medication,dosage,frequency,duration,instructions)
                    VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        pid,
                        session["user_id"],
                        medication,
                        dosage,
                        frequency,
                        duration,
                        instructions
                    )
                )

            conn.commit()
            flash("Prescription saved.", "success")

        return redirect(url_for("prescriptions"))

    with conn.cursor() as c:
        c.execute(
            "SELECT id,first_name,last_name FROM patients ORDER BY last_name,first_name"
        )
        plist = c.fetchall()

        c.execute(
            """SELECT r.*,p.first_name,p.last_name,u.full_name dentist_name
            FROM prescriptions r
            JOIN patients p ON p.id=r.patient_id
            JOIN users u ON u.id=r.dentist_id
            ORDER BY r.prescribed_at DESC
            LIMIT 100"""
        )
        rows = c.fetchall()

    return render_template(
        "prescriptions.html",
        patients=plist,
        prescriptions=rows
    )


@app.route("/payments", methods=["GET", "POST"])
@roles("Admin", "Receptionist")
def payments():
    conn = dbconn()

    if request.method == "POST":
        pid = request.form.get("patient_id", type=int)
        method = request.form.get("payment_method", "Cash")
        description = request.form.get("description", "").strip()

        try:
            amount = Decimal(request.form.get("amount", "0"))
        except InvalidOperation:
            amount = Decimal("0")

        if not pid or amount <= 0:
            flash("Select a patient and enter an amount greater than zero.", "danger")

        elif method not in {"Cash", "GCash", "Card", "Bank Transfer"}:
            flash("Invalid payment method.", "danger")

        else:
            with conn.cursor() as c:
                c.execute(
                    """INSERT INTO payments
                    (patient_id,amount,payment_method,description,received_by)
                    VALUES(%s,%s,%s,%s,%s)""",
                    (pid, amount, method, description, session["user_id"])
                )
                payment_id = c.lastrowid

            conn.commit()
            flash(f"Payment saved. Receipt number: RCPT-{payment_id:06d}", "success")
            return redirect(url_for("receipt", payment_id=payment_id))

        return redirect(url_for("payments"))

    with conn.cursor() as c:
        c.execute(
            "SELECT id,first_name,last_name FROM patients ORDER BY last_name,first_name"
        )
        plist = c.fetchall()

        c.execute(
            """SELECT pay.*,p.first_name,p.last_name
            FROM payments pay
            JOIN patients p ON p.id=pay.patient_id
            ORDER BY pay.payment_date DESC
            LIMIT 100"""
        )
        rows = c.fetchall()

    return render_template(
        "payments.html",
        patients=plist,
        payments=rows
    )


@app.route("/receipt/<int:payment_id>")
@roles("Admin", "Receptionist")
def receipt(payment_id):
    with dbconn().cursor() as c:
        c.execute(
            """SELECT pay.*,p.patient_code,p.first_name,p.last_name,p.phone,
            u.full_name receiver
            FROM payments pay
            JOIN patients p ON p.id=pay.patient_id
            LEFT JOIN users u ON u.id=pay.received_by
            WHERE pay.id=%s""",
            (payment_id,)
        )
        payment = c.fetchone()

    if not payment:
        abort(404)

    return render_template("receipt.html", payment=payment)


@app.route("/reports")
@roles("Admin")
def reports():
    start = request.args.get("start") or date.today().replace(day=1).isoformat()
    end = request.args.get("end") or date.today().isoformat()

    with dbconn().cursor() as c:
        c.execute(
            """SELECT COUNT(*) total FROM patients
            WHERE DATE(created_at) BETWEEN %s AND %s""",
            (start, end)
        )
        new_patients = c.fetchone()["total"]

        c.execute(
            """SELECT COUNT(*) total FROM appointments
            WHERE appointment_date BETWEEN %s AND %s""",
            (start, end)
        )
        appt_count = c.fetchone()["total"]

        c.execute(
            """SELECT COALESCE(SUM(amount),0) total FROM payments
            WHERE DATE(payment_date) BETWEEN %s AND %s""",
            (start, end)
        )
        revenue = c.fetchone()["total"]

        c.execute(
            """SELECT DATE(payment_date) day,COUNT(*) transactions,SUM(amount) total
            FROM payments
            WHERE DATE(payment_date) BETWEEN %s AND %s
            GROUP BY DATE(payment_date)
            ORDER BY day DESC""",
            (start, end)
        )
        daily = c.fetchall()

        c.execute(
            """SELECT t.name,COUNT(*) total FROM appointments a
            JOIN treatments t ON t.name=a.reason
            WHERE a.appointment_date BETWEEN %s AND %s
            GROUP BY t.name
            ORDER BY total DESC
            LIMIT 10""",
            (start, end)
        )
        popular = c.fetchall()

    return render_template(
        "reports.html",
        start=start,
        end=end,
        new_patients=new_patients,
        appt_count=appt_count,
        revenue=revenue,
        daily=daily,
        popular=popular
    )


@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html",
        code=403,
        message="You do not have permission to access this page."
    ), 403


@app.errorhandler(404)
def not_found(error):
    return render_template(
        "error.html",
        code=404,
        message="The page or record could not be found."
    ), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
