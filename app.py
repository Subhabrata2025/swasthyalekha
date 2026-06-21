from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, make_response, send_from_directory
from functools import wraps
from datetime import date, datetime, timedelta
from fpdf import FPDF
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import mysql.connector
import requests
import os
import re

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "clinic_appointment_secret")

DB = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASS", "123456789"),
    "database": os.getenv("DB_NAME", "clinic_db"),
    "charset": "utf8mb4",
    "use_unicode": True,
}


# ─────────────────────────────────────────────
# WHATSAPP CLOUD API CONFIGURATION
# ─────────────────────────────────────────────
WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v20.0")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "")


def normalize_indian_mobile(mobile):
    if not mobile:
        return ""
    digits = re.sub(r"\D", "", str(mobile))
    if len(digits) == 10:
        return "91" + digits
    if digits.startswith("91") and len(digits) == 12:
        return digits
    return digits


def send_whatsapp_text(mobile, message):
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        print("WhatsApp not configured. Missing WHATSAPP_TOKEN or WHATSAPP_PHONE_NUMBER_ID.")
        return False

    to_number = normalize_indian_mobile(mobile)
    if not to_number:
        print("WhatsApp mobile number missing.")
        return False

    url = f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/{WHATSAPP_PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message
        }
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print("WhatsApp text response:", r.status_code, r.text)
        return r.status_code in (200, 201)
    except Exception as e:
        print("WhatsApp text error:", e)
        return False


def send_whatsapp_document_link(mobile, document_url, filename, caption=""):
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        print("WhatsApp not configured. Missing WHATSAPP_TOKEN or WHATSAPP_PHONE_NUMBER_ID.")
        return False

    to_number = normalize_indian_mobile(mobile)
    if not to_number:
        print("WhatsApp mobile number missing.")
        return False

    url = f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/{WHATSAPP_PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "document",
        "document": {
            "link": document_url,
            "filename": filename,
            "caption": caption
        }
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        print("WhatsApp document response:", r.status_code, r.text)
        return r.status_code in (200, 201)
    except Exception as e:
        print("WhatsApp document error:", e)
        return False


def send_registration_whatsapp(patient_id):
    patient = query("SELECT * FROM patients WHERE id=%s", (patient_id,))
    if not patient:
        return False

    msg = f"""✅ Patient Registration Successful

Patient ID: {patient.get('registration_no')}
Name: {patient.get('name')}
Age/Sex: {patient.get('age') or ''} / {patient.get('gender') or ''}
Mobile: {patient.get('mobile') or ''}

You are registered at {session.get('clinic_name', 'Clinic')}.
Thank you."""

    return send_whatsapp_text(patient.get("mobile"), msg)


def build_prescription_whatsapp_message(visit_id):
    data = prescription_data(visit_id)
    patient = data["patient"]
    visit = data["visit"]

    diagnosis = ", ".join([x.get("diagnosis", "") for x in data["diagnoses"] if x.get("diagnosis")]) or "Not mentioned"
    medicines = "\n".join([
        f"- {m.get('medicine_name','')} {m.get('dosage','')} {m.get('frequency','')} {m.get('duration','')}"
        for m in data["meds"]
        if m.get("medicine_name")
    ]) or "No medicine entered"

    tests = ", ".join([x.get("test_name", "") for x in data["tests"] if x.get("test_name")]) or "No test advised"

    msg = f"""🧾 Prescription Summary

Patient ID: {patient.get('registration_no')}
Name: {patient.get('name')}
Date: {safe_date(visit.get('visit_date'))}

Diagnosis:
{diagnosis}

Medicines:
{medicines}

Tests:
{tests}

Please follow the doctor's advice.
{session.get('clinic_name', 'Clinic')}"""

    return patient, msg



UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads", "test_reports")
ALLOWED_REPORT_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_report_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_REPORT_EXTENSIONS


def validate_future_appointment(appointment_date, appointment_time):
    if not appointment_date:
        return False
    try:
        selected = datetime.strptime(f"{appointment_date} {appointment_time or '23:59'}", "%Y-%m-%d %H:%M")
        return selected >= datetime.now()
    except Exception:
        return False

MASTERS = {
    "complaint": ("complain_master", "complaint_name", "Chief Complain Master"),
    "history": ("history_master", "history_text", "Brief History Master"),
    "finding": ("finding_master", "finding_text", "Clinical Findings Master"),
    "diagnosis": ("diagnosis_master", "diagnosis_name", "Diagnosis Master"),
    "test": ("test_master", "test_name", "Test Master"),
    "diet": ("diet_master", "diet_text", "Diet Master"),
    "allergy": ("allergy_master", "allergy_name", "Allergy Master"),
    "medicine": ("medicine_master", "medicine_name", "Medicine Master"),
    "advise": ("advise_master", "advice_text", "Advice Master"),
    "doctor": ("doctor_master", "doctor_name", "Doctor Master"),
    "post_office": ("post_office_master", "post_office_name", "Post Office Master"),
    "district": ("district_master", "district_name", "District Master"),
    "state": ("state_master", "state_name", "State Master"),
}

def db():
    return mysql.connector.connect(**DB)

def query(sql, params=(), many=False, commit=False):
    con = db()
    cur = con.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        if commit:
            con.commit()
            return cur.lastrowid
        return cur.fetchall() if many else cur.fetchone()
    finally:
        cur.close()
        con.close()

def execmany(sql, rows):
    if not rows:
        return
    con = db()
    cur = con.cursor()
    try:
        cur.executemany(sql, rows)
        con.commit()
    finally:
        cur.close()
        con.close()

@app.template_filter("safe_date")
def safe_date(v, fmt="%d/%m/%Y"):
    if not v:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, timedelta):
        s = int(v.total_seconds())
        h = (s // 3600) % 24
        m = (s % 3600) // 60
        return f"{h:02d}:{m:02d}"
    try:
        return v.strftime(fmt)
    except Exception:
        return str(v)

@app.context_processor
def ctx():
    return {"today": date.today().isoformat(), "masters": MASTERS}

def doctor_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if "doctor_id" not in session:
            return redirect(url_for("index"))
        return f(*a, **kw)
    return wrap

def patient_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if "patient_id" not in session:
            return redirect(url_for("index"))
        return f(*a, **kw)
    return wrap

def next_patient_no():
    row = query("SELECT registration_no FROM patients ORDER BY id DESC LIMIT 1")
    if not row or not row.get("registration_no"):
        return "PAT00001"
    m = re.search(r"\d+", row["registration_no"] or "")
    n = int(m.group()) + 1 if m else 1
    return f"PAT{n:05d}"

def next_appointment_no():
    row = query("SELECT appointment_no FROM appointments ORDER BY id DESC LIMIT 1")
    if not row or not row.get("appointment_no"):
        return "APPO00001"
    m = re.search(r"\d+", row["appointment_no"] or "")
    n = int(m.group()) + 1 if m else 1
    return f"APPO{n:05d}"

def get_master_lists():
    return {
        "complaints": query("SELECT complaint_name name FROM complain_master WHERE is_active=1 ORDER BY complaint_name", many=True) or [],
        "histories": query("SELECT history_text name FROM history_master WHERE is_active=1 ORDER BY history_text", many=True) or [],
        "findings": query("SELECT finding_text name FROM finding_master WHERE is_active=1 ORDER BY finding_text", many=True) or [],
        "allergies": query("SELECT allergy_name name FROM allergy_master WHERE is_active=1 ORDER BY allergy_name", many=True) or [],
        "diagnoses": query("SELECT diagnosis_name name FROM diagnosis_master WHERE is_active=1 ORDER BY diagnosis_name", many=True) or [],
        "tests": query("SELECT test_name name FROM test_master WHERE is_active=1 ORDER BY test_name", many=True) or [],
        "diets": query("SELECT diet_text name FROM diet_master WHERE is_active=1 ORDER BY diet_text", many=True) or [],
        "advises": query("SELECT advice_text name FROM advise_master WHERE is_active=1 ORDER BY advice_text", many=True) or [],
        "medicines": query("SELECT medicine_name name FROM medicine_master WHERE is_active=1 ORDER BY medicine_name", many=True) or [],
    }


def get_registration_masters():
    return {
        "doctors": query("SELECT doctor_name name FROM doctor_master WHERE is_active=1 ORDER BY doctor_name", many=True) or [],
        "post_offices": query("SELECT post_office_name name FROM post_office_master WHERE is_active=1 ORDER BY post_office_name", many=True) or [],
        "districts": query("SELECT district_name name FROM district_master WHERE is_active=1 ORDER BY district_name", many=True) or [],
        "states": query("SELECT state_name name FROM state_master WHERE is_active=1 ORDER BY state_name", many=True) or [],
    }


def calculate_age_from_dob(dob_value):
    if not dob_value:
        return None
    try:
        dob = date.fromisoformat(str(dob_value))
        today_value = date.today()
        return today_value.year - dob.year - ((today_value.month, today_value.day) < (dob.month, dob.day))
    except Exception:
        return None

@app.route("/")
def index():
    if "doctor_id" in session:
        return redirect(url_for("doctor_dashboard"))
    if "patient_id" in session:
        return redirect(url_for("patient_dashboard"))
    return render_template("login.html")

@app.route("/doctor/login", methods=["POST"])
def doctor_login():
    u = request.form.get("username", "").strip()
    p = request.form.get("password", "").strip()
    doc = query("SELECT * FROM doctors WHERE username=%s AND password=%s AND is_active=1", (u, p))
    if not doc:
        flash("Invalid doctor login.", "danger")
        return redirect(url_for("index"))
    session.clear()
    session["doctor_id"] = doc["id"]
    session["doctor_name"] = doc["name"]
    session["is_admin"] = doc["is_admin"]
    session["clinic_name"] = doc["clinic_name"] or "Clinic Appointment Software"
    return redirect(url_for("doctor_dashboard"))

@app.route("/patient/login", methods=["POST"])
def patient_login():
    reg = request.form.get("registration_no", "").strip().upper()
    mob = request.form.get("mobile", "").strip()
    pat = query("SELECT * FROM patients WHERE registration_no=%s AND mobile=%s", (reg, mob))
    if not pat:
        flash("Invalid patient registration no or mobile no.", "danger")
        return redirect(url_for("index"))
    session.clear()
    session["patient_id"] = pat["id"]
    session["patient_name"] = pat["name"]
    session["patient_reg"] = pat["registration_no"]
    return redirect(url_for("patient_dashboard"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/appointment", methods=["GET", "POST"])
def appointment_public():
    doctors = query("SELECT * FROM doctors WHERE is_active=1", many=True) or []
    reg_masters = get_registration_masters()
    patient = None
    appointment = None

    if request.method == "POST":
        f = request.form
        mode = f.get("mode")

        if mode == "search":
            patient = query(
                "SELECT * FROM patients WHERE registration_no=%s AND mobile=%s",
                (f.get("registration_no", "").strip().upper(), f.get("mobile", "").strip())
            )
            if not patient:
                flash("Patient not found. Please enter patient details for new appointment.", "warning")

        elif mode == "find_appointment":
            appointment_no = f.get("appointment_no", "").strip().upper()
            mobile = f.get("appointment_mobile", "").strip()
            appointment = query("""
                SELECT a.*, p.name patient_name, p.registration_no, p.mobile, p.age, p.gender
                FROM appointments a
                JOIN patients p ON p.id=a.patient_id
                WHERE a.appointment_no=%s AND p.mobile=%s
            """, (appointment_no, mobile))
            if not appointment:
                flash("Appointment not found. Check Appointment ID and registered mobile number.", "danger")

        elif mode == "update_appointment":
            appointment_no = f.get("appointment_no", "").strip().upper()
            mobile = f.get("appointment_mobile", "").strip()
            appt = query("""
                SELECT a.*, p.name patient_name, p.registration_no, p.mobile, p.age, p.gender
                FROM appointments a
                JOIN patients p ON p.id=a.patient_id
                WHERE a.appointment_no=%s AND p.mobile=%s
            """, (appointment_no, mobile))

            if not appt:
                flash("Appointment not found. Cannot update.", "danger")
            elif appt.get("status") == "Registered":
                flash("Registered appointment cannot be updated.", "warning")
            elif not validate_future_appointment(f.get("appointment_date"), f.get("appointment_time")):
                flash("Appointment date and time cannot be less than current system date/time.", "danger")
                appointment = appt
            else:
                query("""
                    UPDATE appointments
                    SET doctor_id=%s,
                        appointment_date=%s,
                        appointment_time=%s,
                        slot=%s,
                        reason=%s,
                        status='Scheduled'
                    WHERE id=%s
                """, (
                    f.get("doctor_id"),
                    f.get("appointment_date"),
                    f.get("appointment_time") or None,
                    f.get("slot"),
                    f.get("reason"),
                    appt["id"]
                ), commit=True)
                flash(f"Appointment {appointment_no} updated successfully.", "success")
                appointment = query("""
                    SELECT a.*, p.name patient_name, p.registration_no, p.mobile, p.age, p.gender
                    FROM appointments a
                    JOIN patients p ON p.id=a.patient_id
                    WHERE a.id=%s
                """, (appt["id"],))

        elif mode == "cancel_appointment":
            appointment_no = f.get("appointment_no", "").strip().upper()
            mobile = f.get("appointment_mobile", "").strip()
            appt = query("""
                SELECT a.*
                FROM appointments a
                JOIN patients p ON p.id=a.patient_id
                WHERE a.appointment_no=%s AND p.mobile=%s
            """, (appointment_no, mobile))

            if not appt:
                flash("Appointment not found. Cannot cancel.", "danger")
            elif appt.get("status") == "Registered":
                flash("Registered appointment cannot be cancelled.", "warning")
            else:
                # Delete so it disappears from Appointment List completely.
                query("DELETE FROM appointments WHERE id=%s", (appt["id"],), commit=True)
                flash(f"Appointment {appointment_no} cancelled successfully and removed from appointment list.", "success")
                appointment = None

        elif mode == "save":
            # PAT ID is always auto-generated for new patients. User cannot enter it.
            mobile = f.get("mobile", "").strip()
            existing_reg = f.get("existing_registration_no", "").strip().upper()
            patient = None

            if existing_reg and mobile:
                patient = query("SELECT * FROM patients WHERE registration_no=%s AND mobile=%s", (existing_reg, mobile))

            computed_age = f.get("age") or calculate_age_from_dob(f.get("dob"))

            if patient:
                pid = patient["id"]
            else:
                reg = next_patient_no()
                pid = query("""
                    INSERT INTO patients
                    (registration_no,name,dob,age,gender,mobile,email,address,post_office,district,state,pincode,is_registered,created_at)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,NOW())
                """, (
                    reg, f.get("name"), f.get("dob") or None, computed_age,
                    f.get("gender"), mobile, f.get("email"), f.get("address"),
                    f.get("post_office"), f.get("district"), f.get("state"), f.get("pincode")
                ), commit=True)

            if not validate_future_appointment(f.get("appointment_date"), f.get("appointment_time")):
                flash("Appointment date and time cannot be less than current system date/time.", "danger")
                return render_template("appointment.html", doctors=doctors, patient=patient, appointment=appointment, reg_masters=reg_masters)

            appointment_no = next_appointment_no()
            query("""
                INSERT INTO appointments
                (appointment_no,patient_id,doctor_id,appointment_date,appointment_time,slot,reason,status,booked_by)
                VALUES(%s,%s,%s,%s,%s,%s,%s,'Scheduled','Patient')
            """, (
                appointment_no, pid, f.get("doctor_id"), f.get("appointment_date"),
                f.get("appointment_time") or None, f.get("slot"), f.get("reason")
            ), commit=True)
            flash(f"Appointment booked successfully. Appointment ID: {appointment_no}", "success")
            # Stay on same form after save, with blank new appointment area.
            patient = None

    return render_template("appointment.html", doctors=doctors, patient=patient, appointment=appointment, reg_masters=reg_masters)

@app.route("/doctor/dashboard")
@doctor_required
def doctor_dashboard():
    start = request.args.get("from") or date.today().isoformat()
    end = request.args.get("to") or date.today().isoformat()
    appointments = query("""
        SELECT a.*, p.name patient_name, p.registration_no, p.mobile, p.age, p.gender
        FROM appointments a
        JOIN patients p ON p.id=a.patient_id
        WHERE a.appointment_date BETWEEN %s AND %s
          AND COALESCE(a.status,'Scheduled')='Scheduled'
        ORDER BY a.appointment_date, a.appointment_time, a.id
    """, (start, end), many=True) or []
    registered_patients = query("""
        SELECT *
        FROM patients
        WHERE is_registered=1 AND DATE(registered_on) BETWEEN %s AND %s
        ORDER BY registered_on DESC, id DESC
    """, (start, end), many=True) or []
    test_counts = query("""
        SELECT t.test_name, COUNT(*) count
        FROM tests_advised t JOIN clinical_visits v ON v.id=t.visit_id
        WHERE v.visit_date BETWEEN %s AND %s
        GROUP BY t.test_name ORDER BY count DESC
    """, (start, end), many=True) or []
    diag_counts = query("""
        SELECT d.diagnosis, COUNT(*) count
        FROM diagnoses d JOIN clinical_visits v ON v.id=d.visit_id
        WHERE v.visit_date BETWEEN %s AND %s
        GROUP BY d.diagnosis ORDER BY count DESC
    """, (start, end), many=True) or []
    med_counts = query("""
        SELECT m.medicine_name, COUNT(*) count
        FROM medicines_prescribed m JOIN clinical_visits v ON v.id=m.visit_id
        WHERE v.visit_date BETWEEN %s AND %s
        GROUP BY m.medicine_name ORDER BY count DESC
    """, (start, end), many=True) or []

    # Dashboard chart data: calculated from the same registered_patients list,
    # so both charts automatically respect the selected date range.
    age_buckets = {
        "0-15": 0,
        "16-40": 0,
        "41-60": 0,
        "61-100": 0
    }
    gender_counts = {
        "Male": 0,
        "Female": 0
    }

    for p in registered_patients:
        try:
            age_value = int(float(str(p.get("age") or 0).strip() or 0))
        except Exception:
            age_value = 0

        if 0 <= age_value <= 15:
            age_buckets["0-15"] += 1
        elif 16 <= age_value <= 40:
            age_buckets["16-40"] += 1
        elif 41 <= age_value <= 60:
            age_buckets["41-60"] += 1
        elif 61 <= age_value <= 100:
            age_buckets["61-100"] += 1

        gender = str(p.get("gender") or "").strip().lower()
        if gender.startswith("m"):
            gender_counts["Male"] += 1
        elif gender.startswith("f"):
            gender_counts["Female"] += 1

    age_chart_data = [{"range": k, "count": v} for k, v in age_buckets.items()]
    gender_chart_data = [{"gender": k, "count": v} for k, v in gender_counts.items()]

    return render_template(
        "doctor/dashboard.html",
        appointments=appointments,
        patients=registered_patients,
        test_counts=test_counts,
        diag_counts=diag_counts,
        med_counts=med_counts,
        age_chart_data=age_chart_data,
        gender_chart_data=gender_chart_data,
        start=start,
        end=end
    )

@app.route("/doctor/register-from-appointment/<int:appointment_id>", methods=["GET", "POST"])
@doctor_required
def register_from_appointment(appointment_id):
    appt = query("""
        SELECT a.*, p.id patient_id, p.registration_no, p.name, p.dob, p.age, p.gender,
               p.mobile, p.email, p.address, p.post_office, p.district, p.state, p.pincode,
               p.height, p.weight, p.bp, p.pulse, p.temp
        FROM appointments a JOIN patients p ON p.id=a.patient_id
        WHERE a.id=%s
    """, (appointment_id,))
    if not appt:
        flash("Appointment not found.", "danger")
        return redirect(url_for("doctor_dashboard"))

    if request.method == "POST":
        f = request.form
        computed_age = f.get("age") or calculate_age_from_dob(f.get("dob"))
        query("""
            UPDATE patients SET
            name=%s, dob=%s, age=%s, gender=%s, mobile=%s, email=%s,
            address=%s, post_office=%s, district=%s, state=%s, pincode=%s,
            height=%s, weight=%s, bp=%s, pulse=%s, temp=%s,
            is_registered=1, registered_on=NOW(), registered_by=%s
            WHERE id=%s
        """, (
            f.get("name"), f.get("dob") or None, computed_age, f.get("gender"),
            f.get("mobile"), f.get("email"), f.get("address"), f.get("post_office"),
            f.get("district"), f.get("state"), f.get("pincode"),
            f.get("height"), f.get("weight"), f.get("bp"), f.get("pulse"), f.get("temp"),
            session["doctor_id"], appt["patient_id"]
        ), commit=True)

        query("UPDATE appointments SET status='Registered', registered_on=CURDATE() WHERE id=%s", (appointment_id,), commit=True)
        send_registration_whatsapp(appt["patient_id"])
        flash("Patient registered successfully from appointment. WhatsApp sent if API is configured.", "success")
        patient = query("SELECT * FROM patients WHERE id=%s", (appt["patient_id"],))
        return render_template("doctor/register_patient.html", patient=patient, appointment=appt, review_mode=False, reg_masters=get_registration_masters())

    return render_template("doctor/register_patient.html", patient=appt, appointment=appt, review_mode=False, reg_masters=get_registration_masters())

@app.route("/doctor/register-patient", methods=["GET", "POST"])
@doctor_required
def register_patient():
    patient = None
    review_mode = False
    if request.method == "POST":
        f = request.form
        mode = f.get("mode", "new")

        if mode == "search_review":
            q = f.get("review_patient_id", "").strip().upper()
            patient = query("SELECT * FROM patients WHERE registration_no=%s OR mobile=%s OR id=%s", (q, q, q if q.isdigit() else 0))
            review_mode = True
            if not patient:
                flash("Existing patient not found.", "danger")
            return render_template("doctor/register_patient.html", patient=patient, appointment=None, review_mode=True, reg_masters=get_registration_masters())

        computed_age = f.get("age") or calculate_age_from_dob(f.get("dob"))

        if mode == "review_save":
            pid = f.get("patient_id")
            if not pid:
                flash("Please search existing patient first.", "danger")
                return redirect(url_for("register_patient"))
            query("""
                UPDATE patients SET
                name=%s, dob=%s, age=%s, gender=%s, mobile=%s, email=%s,
                address=%s, post_office=%s, district=%s, state=%s, pincode=%s,
                height=%s, weight=%s, bp=%s, pulse=%s, temp=%s,
                is_registered=1, registered_on=NOW(), registered_by=%s
                WHERE id=%s
            """, (
                f.get("name"), f.get("dob") or None, computed_age, f.get("gender"),
                f.get("mobile"), f.get("email"), f.get("address"), f.get("post_office"),
                f.get("district"), f.get("state"), f.get("pincode"),
                f.get("height"), f.get("weight"), f.get("bp"), f.get("pulse"), f.get("temp"),
                session["doctor_id"], pid
            ), commit=True)
            send_registration_whatsapp(pid)
            flash("Existing patient reviewed and registered for today. WhatsApp sent if API is configured.", "success")
            patient = query("SELECT * FROM patients WHERE id=%s", (pid,))
            return render_template("doctor/register_patient.html", patient=patient, appointment=None, review_mode=True, reg_masters=get_registration_masters())

        reg = next_patient_no()
        pid = query("""
            INSERT INTO patients
            (registration_no,name,dob,age,gender,mobile,email,address,post_office,district,state,pincode,
             height,weight,bp,pulse,temp,registered_by,is_registered,registered_on)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,NOW())
        """, (
            reg, f.get("name"), f.get("dob") or None, computed_age, f.get("gender"),
            f.get("mobile"), f.get("email"), f.get("address"), f.get("post_office"),
            f.get("district"), f.get("state"), f.get("pincode"), f.get("height"),
            f.get("weight"), f.get("bp"), f.get("pulse"), f.get("temp"), session["doctor_id"]
        ), commit=True)
        send_registration_whatsapp(pid)
        flash(f"Patient registered. Patient ID: {reg}. WhatsApp sent if API is configured.", "success")
        patient = query("SELECT * FROM patients WHERE id=%s", (pid,))
        return render_template("doctor/register_patient.html", patient=patient, appointment=None, review_mode=False, reg_masters=get_registration_masters())

    return render_template("doctor/register_patient.html", patient=patient, appointment=None, review_mode=review_mode, reg_masters=get_registration_masters())

@app.route("/doctor/register-doctor", methods=["GET", "POST"])
@doctor_required
def register_doctor():
    if not session.get("is_admin"):
        flash("Admin access required.", "danger")
        return redirect(url_for("doctor_dashboard"))
    if request.method == "POST":
        f = request.form
        query("""
            INSERT INTO doctors
            (name,specialization,qualification,registration_no,phone,email,username,password,clinic_name,clinic_address,is_admin)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            f.get("name"), f.get("specialization"), f.get("qualification"), f.get("registration_no"),
            f.get("phone"), f.get("email"), f.get("username"), f.get("password"),
            f.get("clinic_name"), f.get("clinic_address"), int(f.get("is_admin", 0))
        ), commit=True)
        flash("Doctor registered successfully.", "success")
        return redirect(url_for("doctor_dashboard"))
    return render_template("doctor/register_doctor.html")

@app.route("/doctor/clinical/<int:patient_id>")
@doctor_required
def clinical_form(patient_id):
    p = query("SELECT * FROM patients WHERE id=%s", (patient_id,))
    visits = query("SELECT * FROM clinical_visits WHERE patient_id=%s ORDER BY visit_date DESC, id DESC", (patient_id,), many=True) or []
    return render_template(
        "doctor/clinical.html",
        patient=p,
        visits=visits,
        visit=None,
        clinical_data={},
        edit_mode=False,
        master_lists=get_master_lists()
    )

@app.route("/api/save-visit", methods=["POST"])
@doctor_required
def save_visit():
    d = request.json
    pid = d["patient_id"]
    visit_id = d.get("visit_id")
    if visit_id:
        query("""
            UPDATE clinical_visits
            SET height=%s, weight=%s, bp=%s, pulse=%s, temp=%s, notes=%s
            WHERE id=%s
        """, (
            d.get("height"), d.get("weight"), d.get("bp"), d.get("pulse"),
            d.get("temp"), d.get("notes"), visit_id
        ), commit=True)
        for table in ["chief_complaints","past_histories","clinical_findings","allergies_noted","diagnoses","tests_advised","diet_advised","advise_given","medicines_prescribed"]:
            query(f"DELETE FROM {table} WHERE visit_id=%s", (visit_id,), commit=True)
        vid = int(visit_id)
    else:
        vid = query("""
            INSERT INTO clinical_visits
            (patient_id,doctor_id,visit_date,visit_time,height,weight,bp,pulse,temp,notes)
            VALUES(%s,%s,CURDATE(),CURTIME(),%s,%s,%s,%s,%s,%s)
        """, (
            pid, session["doctor_id"], d.get("height"), d.get("weight"), d.get("bp"),
            d.get("pulse"), d.get("temp"), d.get("notes")
        ), commit=True)
    execmany("INSERT INTO chief_complaints(visit_id,patient_id,complaint,duration) VALUES(%s,%s,%s,%s)", [(vid,pid,x.get("value"),x.get("duration")) for x in d.get("complaints",[]) if x.get("value")])
    execmany("INSERT INTO past_histories(visit_id,patient_id,history) VALUES(%s,%s,%s)", [(vid,pid,x.get("value")) for x in d.get("histories",[]) if x.get("value")])
    execmany("INSERT INTO clinical_findings(visit_id,patient_id,finding) VALUES(%s,%s,%s)", [(vid,pid,x.get("value")) for x in d.get("findings",[]) if x.get("value")])
    execmany("INSERT INTO allergies_noted(visit_id,patient_id,allergy) VALUES(%s,%s,%s)", [(vid,pid,x.get("value")) for x in d.get("allergies",[]) if x.get("value")])
    execmany("INSERT INTO diagnoses(visit_id,patient_id,diagnosis,comment) VALUES(%s,%s,%s,%s)", [(vid,pid,x.get("value"),x.get("comment")) for x in d.get("diagnoses",[]) if x.get("value")])
    execmany("INSERT INTO tests_advised(visit_id,patient_id,test_name,comment,reminder_date) VALUES(%s,%s,%s,%s,%s)", [(vid,pid,x.get("value"),x.get("comment"),x.get("reminder_date") or None) for x in d.get("tests",[]) if x.get("value")])
    execmany("INSERT INTO diet_advised(visit_id,patient_id,diet) VALUES(%s,%s,%s)", [(vid,pid,x.get("value")) for x in d.get("diets",[]) if x.get("value")])
    execmany("INSERT INTO advise_given(visit_id,patient_id,advice) VALUES(%s,%s,%s)", [(vid,pid,x.get("value")) for x in d.get("advises",[]) if x.get("value")])
    execmany("""
        INSERT INTO medicines_prescribed
        (visit_id,patient_id,medicine_name,dosage,schedule_time,duration,frequency,composition,reminder_enabled)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, [
        (vid,pid,x.get("name"),x.get("dosage"),x.get("schedule_time"),x.get("duration"),
         x.get("frequency"),x.get("composition"),int(x.get("reminder",0) or 0))
        for x in d.get("medicines",[]) if x.get("name")
    ])
    return jsonify({"success": True, "visit_id": vid})

@app.route("/api/recall/<int:patient_id>/<cat>")
@doctor_required
def recall(patient_id, cat):
    last = query("SELECT id FROM clinical_visits WHERE patient_id=%s ORDER BY id DESC LIMIT 1", (patient_id,))
    if not last:
        return jsonify([])
    vid = last["id"]
    sql = {
        "complaints": "SELECT complaint value,duration FROM chief_complaints WHERE visit_id=%s",
        "histories": "SELECT history value FROM past_histories WHERE visit_id=%s",
        "findings": "SELECT finding value FROM clinical_findings WHERE visit_id=%s",
        "allergies": "SELECT allergy value FROM allergies_noted WHERE visit_id=%s",
        "diagnoses": "SELECT diagnosis value, comment FROM diagnoses WHERE visit_id=%s",
        "tests": "SELECT test_name value, comment, DATE_FORMAT(reminder_date, '%Y-%m-%d') reminder_date FROM tests_advised WHERE visit_id=%s",
        "diets": "SELECT diet value FROM diet_advised WHERE visit_id=%s",
        "advises": "SELECT advice value FROM advise_given WHERE visit_id=%s",
        "medicines": "SELECT medicine_name name,dosage,schedule_time,duration,frequency,composition,reminder_enabled reminder FROM medicines_prescribed WHERE visit_id=%s",
    }.get(cat)
    rows = query(sql, (vid,), many=True) if sql else []
    return jsonify(rows or [])

@app.route("/doctor/prescription/<int:visit_id>")
@doctor_required
def prescription(visit_id):
    return render_template("doctor/prescription.html", **prescription_data(visit_id))

def prescription_data(visit_id):
    v = query("SELECT * FROM clinical_visits WHERE id=%s", (visit_id,))
    p = query("SELECT * FROM patients WHERE id=%s", (v["patient_id"],))
    d = query("SELECT * FROM doctors WHERE id=%s", (v["doctor_id"],))
    return {
        "visit": v, "patient": p, "doctor": d,
        "complaints": query("SELECT * FROM chief_complaints WHERE visit_id=%s", (visit_id,), many=True) or [],
        "findings": query("SELECT * FROM clinical_findings WHERE visit_id=%s", (visit_id,), many=True) or [],
        "allergies": query("SELECT * FROM allergies_noted WHERE visit_id=%s", (visit_id,), many=True) or [],
        "diagnoses": query("SELECT * FROM diagnoses WHERE visit_id=%s", (visit_id,), many=True) or [],
        "tests": query("SELECT * FROM tests_advised WHERE visit_id=%s", (visit_id,), many=True) or [],
        "diets": query("SELECT * FROM diet_advised WHERE visit_id=%s", (visit_id,), many=True) or [],
        "meds": query("SELECT * FROM medicines_prescribed WHERE visit_id=%s", (visit_id,), many=True) or [],
        "advises": query("SELECT * FROM advise_given WHERE visit_id=%s", (visit_id,), many=True) or [],
    }

@app.route("/doctor/prescription/<int:visit_id>/pdf")
@doctor_required
def prescription_pdf(visit_id):
    data = prescription_data(visit_id)
    p, v, d = data["patient"], data["visit"], data["doctor"]
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 8, d.get("clinic_name") or "Clinic Appointment Software", 0, 1, "C")
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 6, d.get("clinic_address") or "", 0, 1, "C")
    pdf.ln(5)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(70, 8, f"{p['name']}", 1)
    pdf.cell(50, 8, f"REG NO {p['registration_no']}", 1)
    pdf.cell(70, 8, f"DATE {safe_date(v['visit_date'])}", 1, 1)
    pdf.cell(35, 8, f"HEIGHT {v.get('height') or ''}", 1)
    pdf.cell(35, 8, f"WEIGHT {v.get('weight') or ''}", 1)
    pdf.cell(35, 8, f"BP {v.get('bp') or ''}", 1)
    pdf.cell(35, 8, f"PULSE {v.get('pulse') or ''}", 1)
    pdf.cell(50, 8, f"TEMP {v.get('temp') or ''}", 1, 1)
    def section(title, rows, key):
        pdf.set_font("Arial", "B", 10)
        pdf.cell(0, 8, title, 1, 1)
        pdf.set_font("Arial", "", 9)
        if rows:
            for r in rows:
                pdf.multi_cell(0, 7, "- " + str(r.get(key) or r.get("medicine_name") or r.get("diagnosis") or r.get("test_name") or ""), 1)
        else:
            pdf.cell(0, 8, "", 1, 1)
    section("CHIEF COMPLAINT", data["complaints"], "complaint")
    section("CLINICAL FINDINGS", data["findings"], "finding")
    section("ALLERGY", data["allergies"], "allergy")
    section("DIAGNOSIS", data["diagnoses"], "diagnosis")
    section("MEDICINE", data["meds"], "medicine_name")
    section("ADVISE", data["advises"], "advice")
    section("DIET / TEST NEEDED", data["tests"], "test_name")
    pdf.cell(0, 10, "DOCTOR'S SIGNATURE ______________________", 0, 1, "R")
    resp = make_response(pdf.output(dest="S").encode("latin-1"))
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f"attachment; filename=prescription_{visit_id}.pdf"
    return resp

@app.route("/doctor/test-report/<int:patient_id>", methods=["GET", "POST"])
@doctor_required
def test_report(patient_id):
    return test_report_common(patient_id, "Doctor")

@app.route("/patient/test-report", methods=["GET", "POST"])
@patient_required
def patient_test_report():
    return test_report_common(session["patient_id"], "Patient")

def test_report_common(patient_id, uploaded_by):
    patient = query("SELECT * FROM patients WHERE id=%s", (patient_id,))
    if not patient:
        flash("Patient not found.", "danger")
        return redirect(url_for("doctor_dashboard") if uploaded_by == "Doctor" else url_for("patient_dashboard"))

    if request.method == "POST":
        f = request.form
        advised_id = f.get("advised_test_id") or None
        filename_to_save = None

        file = request.files.get("report_file")
        if file and file.filename:
            if not allowed_report_file(file.filename):
                flash("Only PDF, JPG, JPEG and PNG reports are allowed.", "danger")
                return redirect(request.url)

            safe_name = secure_filename(file.filename)
            filename_to_save = f"patient_{patient_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{safe_name}"
            file.save(os.path.join(UPLOAD_FOLDER, filename_to_save))

        query("""
            INSERT INTO test_reports
            (
                patient_id,
                advised_test_id,
                test_name,
                result,
                normal_range,
                remarks,
                is_abnormal,
                report_date,
                uploaded_by,
                file_name
            )
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            patient_id,
            advised_id,
            f.get("test_name"),
            f.get("result"),
            f.get("normal_range"),
            f.get("remarks"),
            int(f.get("is_abnormal", 0)),
            f.get("report_date") or None,
            uploaded_by,
            filename_to_save
        ), commit=True)

        flash("Test report saved successfully.", "success")
        return redirect(request.url)

    advised_tests = query("""
        SELECT t.*, cv.visit_date
        FROM tests_advised t
        JOIN clinical_visits cv ON cv.id=t.visit_id
        WHERE t.patient_id=%s
        ORDER BY cv.visit_date DESC, t.id DESC
    """, (patient_id,), many=True) or []

    reports = query("""
        SELECT tr.*, ta.test_name advised_test_name, cv.visit_date advised_date
        FROM test_reports tr
        LEFT JOIN tests_advised ta ON ta.id=tr.advised_test_id
        LEFT JOIN clinical_visits cv ON cv.id=ta.visit_id
        WHERE tr.patient_id=%s
        ORDER BY tr.report_date DESC, tr.id DESC
    """, (patient_id,), many=True) or []

    template = "doctor/test_report.html" if uploaded_by == "Doctor" else "patient/test_report.html"

    return render_template(
        template,
        patient=patient,
        reports=reports,
        advised_tests=advised_tests,
        uploaded_by=uploaded_by
    )



@app.route("/doctor/masters")
@doctor_required
def masters_index():
    return render_template("doctor/masters/index.html")

@app.route("/doctor/masters/<typ>", methods=["GET", "POST"])
@doctor_required
def master_form(typ):
    table, col, title = MASTERS[typ]
    if request.method == "POST":
        action = request.form.get("action")
        rid = request.form.get("id")
        name = request.form.get("name")
        if action == "add":
            query(f"INSERT INTO {table}({col}) VALUES(%s)", (name,), commit=True)
        elif action == "update":
            query(f"UPDATE {table} SET {col}=%s WHERE id=%s", (name, rid), commit=True)
        elif action == "delete":
            query(f"UPDATE {table} SET is_active=0 WHERE id=%s", (rid,), commit=True)
        elif action == "restore":
            query(f"UPDATE {table} SET is_active=1 WHERE id=%s", (rid,), commit=True)
        return redirect(url_for("master_form", typ=typ))
    rows = query(f"SELECT * FROM {table} ORDER BY id DESC", many=True) or []
    return render_template("doctor/masters/form.html", typ=typ, title=title, col=col, rows=rows)

@app.route("/doctor/history")
@doctor_required
def history():
    q = request.args.get("q", "").strip()
    patients, visits, selected = [], [], None
    if q:
        patients = query("SELECT * FROM patients WHERE registration_no=%s OR mobile=%s OR id=%s", (q.upper(), q, q if q.isdigit() else 0), many=True) or []
        if len(patients) == 1:
            selected = patients[0]
            visits = query("SELECT * FROM clinical_visits WHERE patient_id=%s ORDER BY id DESC", (selected["id"],), many=True) or []
    return render_template("doctor/history.html", q=q, patients=patients, selected=selected, visits=visits)

@app.route("/patient/dashboard")
@patient_required
def patient_dashboard():
    p = query("SELECT * FROM patients WHERE id=%s", (session["patient_id"],))
    visits = query("SELECT * FROM clinical_visits WHERE patient_id=%s ORDER BY id DESC LIMIT 3", (p["id"],), many=True) or []
    details = []
    for v in visits:
        v["meds"] = query("SELECT * FROM medicines_prescribed WHERE visit_id=%s", (v["id"],), many=True) or []
        v["tests"] = query("SELECT * FROM tests_advised WHERE visit_id=%s", (v["id"],), many=True) or []
        details.append(v)
    appts = query("""
        SELECT a.*, d.name doctor_name
        FROM appointments a JOIN doctors d ON d.id=a.doctor_id
        WHERE patient_id=%s AND COALESCE(a.status,'Scheduled') <> 'Cancelled' ORDER BY appointment_date DESC
    """, (p["id"],), many=True) or []
    return render_template("patient/dashboard.html", patient=p, visits=details, appts=appts)

@app.route("/patient/book", methods=["GET", "POST"])
@patient_required
def patient_book():
    doctors = query("SELECT * FROM doctors WHERE is_active=1", many=True) or []
    if request.method == "POST":
        f = request.form
        if not validate_future_appointment(f.get("appointment_date"), f.get("appointment_time")):
            flash("Appointment date and time cannot be less than current system date/time.", "danger")
            return render_template("patient/book.html", doctors=doctors)

        appointment_no = next_appointment_no()
        query("""
            INSERT INTO appointments
            (appointment_no,patient_id,doctor_id,appointment_date,appointment_time,slot,reason,status,booked_by)
            VALUES(%s,%s,%s,%s,%s,%s,%s,'Scheduled','Patient')
        """, (appointment_no, session["patient_id"], f.get("doctor_id"), f.get("appointment_date"), f.get("appointment_time") or None, f.get("slot"), f.get("reason")), commit=True)
        flash(f"Appointment booked successfully. Appointment ID: {appointment_no}", "success")
        return redirect(url_for("patient_dashboard"))
    return render_template("patient/book.html", doctors=doctors)

@app.route("/doctor/edit-patient/<int:patient_id>", methods=["GET", "POST"])
@doctor_required
def edit_patient(patient_id):
    patient = query("SELECT * FROM patients WHERE id=%s", (patient_id,))
    if not patient:
        flash("Patient not found.", "danger")
        return redirect(url_for("doctor_dashboard"))
    if request.method == "POST":
        f = request.form
        query("""
            UPDATE patients SET
            name=%s, dob=%s, age=%s, gender=%s, mobile=%s, email=%s,
            address=%s, post_office=%s, district=%s, state=%s, pincode=%s,
            height=%s, weight=%s, bp=%s, pulse=%s, temp=%s
            WHERE id=%s
        """, (
            f.get("name"), f.get("dob") or None, f.get("age") or None,
            f.get("gender"), f.get("mobile"), f.get("email"), f.get("address"),
            f.get("post_office"), f.get("district"), f.get("state"), f.get("pincode"),
            f.get("height"), f.get("weight"), f.get("bp"), f.get("pulse"), f.get("temp"),
            patient_id
        ), commit=True)
        flash("Patient registration details updated successfully.", "success")
        return redirect(url_for("clinical_form", patient_id=patient_id))
    return render_template("doctor/edit_patient.html", patient=patient, reg_masters=get_registration_masters())

@app.route("/doctor/edit-visit/<int:visit_id>")
@doctor_required
def edit_visit(visit_id):
    visit = query("SELECT * FROM clinical_visits WHERE id=%s", (visit_id,))
    if not visit:
        flash("Clinical visit not found.", "danger")
        return redirect(url_for("doctor_dashboard"))
    patient = query("SELECT * FROM patients WHERE id=%s", (visit["patient_id"],))
    clinical_data = {
        "complaints": query("SELECT complaint value, duration FROM chief_complaints WHERE visit_id=%s", (visit_id,), many=True) or [],
        "histories": query("SELECT history value FROM past_histories WHERE visit_id=%s", (visit_id,), many=True) or [],
        "findings": query("SELECT finding value FROM clinical_findings WHERE visit_id=%s", (visit_id,), many=True) or [],
        "allergies": query("SELECT allergy value FROM allergies_noted WHERE visit_id=%s", (visit_id,), many=True) or [],
        "diagnoses": query("SELECT diagnosis value, comment FROM diagnoses WHERE visit_id=%s", (visit_id,), many=True) or [],
        "tests": query("SELECT test_name value, comment, DATE_FORMAT(reminder_date, '%Y-%m-%d') reminder_date FROM tests_advised WHERE visit_id=%s", (visit_id,), many=True) or [],
        "diets": query("SELECT diet value FROM diet_advised WHERE visit_id=%s", (visit_id,), many=True) or [],
        "advises": query("SELECT advice value FROM advise_given WHERE visit_id=%s", (visit_id,), many=True) or [],
        "medicines": query("""
            SELECT medicine_name name, dosage, schedule_time, duration,
                   frequency, composition, reminder_enabled reminder
            FROM medicines_prescribed WHERE visit_id=%s
        """, (visit_id,), many=True) or []
    }
    return render_template(
        "doctor/clinical.html",
        patient=patient,
        visits=[],
        visit=visit,
        clinical_data=clinical_data,
        edit_mode=True,
        master_lists=get_master_lists()
    )


@app.route("/doctor/prescription/<int:visit_id>/whatsapp")
@doctor_required
def prescription_whatsapp(visit_id):
    patient, msg = build_prescription_whatsapp_message(visit_id)

    text_sent = send_whatsapp_text(patient.get("mobile"), msg)

    document_sent = False
    if PUBLIC_BASE_URL:
        pdf_url = f"{PUBLIC_BASE_URL.rstrip('/')}{url_for('prescription_pdf', visit_id=visit_id)}"
        document_sent = send_whatsapp_document_link(
            patient.get("mobile"),
            pdf_url,
            f"Prescription_{visit_id}.pdf",
            "Prescription PDF"
        )

    if text_sent or document_sent:
        flash("Prescription sent on WhatsApp successfully.", "success")
    else:
        flash("WhatsApp sending failed or API is not configured. Check .env values and server logs.", "warning")

    return redirect(url_for("prescription", visit_id=visit_id))


@app.route("/patient/appointment/<int:appointment_id>/edit", methods=["GET", "POST"])
@patient_required
def patient_edit_appointment(appointment_id):
    appointment = query("""
        SELECT * FROM appointments
        WHERE id=%s AND patient_id=%s
    """, (appointment_id, session["patient_id"]))

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("patient_dashboard"))

    if appointment.get("status") == "Cancelled":
        flash("Cancelled appointment cannot be updated.", "warning")
        return redirect(url_for("patient_dashboard"))

    doctors = query("SELECT * FROM doctors WHERE is_active=1", many=True) or []

    if request.method == "POST":
        f = request.form
        if not validate_future_appointment(f.get("appointment_date"), f.get("appointment_time")):
            flash("Appointment date and time cannot be less than current system date/time.", "danger")
            return render_template("patient/edit_appointment.html", appointment=appointment, doctors=doctors)

        query("""
            UPDATE appointments
            SET doctor_id=%s,
                appointment_date=%s,
                appointment_time=%s,
                slot=%s,
                reason=%s,
                status='Scheduled'
            WHERE id=%s AND patient_id=%s
        """, (
            f.get("doctor_id"),
            f.get("appointment_date"),
            f.get("appointment_time") or None,
            f.get("slot"),
            f.get("reason"),
            appointment_id,
            session["patient_id"]
        ), commit=True)

        flash("Appointment updated successfully.", "success")
        return redirect(url_for("patient_dashboard"))

    return render_template("patient/edit_appointment.html", appointment=appointment, doctors=doctors)


@app.route("/patient/appointment/<int:appointment_id>/cancel")
@patient_required
def patient_cancel_appointment(appointment_id):
    query("""
        DELETE FROM appointments
        WHERE id=%s AND patient_id=%s AND status <> 'Registered'
    """, (appointment_id, session["patient_id"]), commit=True)

    flash("Appointment cancelled successfully and removed from appointment list.", "success")
    return redirect(url_for("patient_dashboard"))


@app.route("/patient/prescriptions")
@patient_required
def patient_prescriptions():
    visits = query("""
        SELECT cv.*, d.name doctor_name
        FROM clinical_visits cv
        JOIN doctors d ON d.id=cv.doctor_id
        WHERE cv.patient_id=%s
        ORDER BY cv.visit_date DESC, cv.id DESC
    """, (session["patient_id"],), many=True) or []

    return render_template("patient/prescriptions.html", visits=visits)


@app.route("/patient/prescription/<int:visit_id>")
@patient_required
def patient_prescription_view(visit_id):
    visit = query("SELECT * FROM clinical_visits WHERE id=%s AND patient_id=%s", (visit_id, session["patient_id"]))
    if not visit:
        flash("Prescription not found.", "danger")
        return redirect(url_for("patient_prescriptions"))
    return render_template("doctor/prescription.html", **prescription_data(visit_id))


@app.route("/patient/prescription/<int:visit_id>/pdf")
@patient_required
def patient_prescription_pdf(visit_id):
    visit = query("SELECT * FROM clinical_visits WHERE id=%s AND patient_id=%s", (visit_id, session["patient_id"]))
    if not visit:
        flash("Prescription not found.", "danger")
        return redirect(url_for("patient_prescriptions"))
    return prescription_pdf(visit_id)


@app.route("/uploads/test_reports/<path:filename>")
def uploaded_test_report(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
