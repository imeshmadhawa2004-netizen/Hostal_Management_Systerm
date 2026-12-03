import os
import uuid

from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.utils import secure_filename

from hmms.db import fetch_all, fetch_one, get_db
from hmms.decorators import role_required, verify_csrf

student_bp = Blueprint("student", __name__, url_prefix="/student")


def owned_complaint(complaint_id):
    complaint = fetch_one(
        "SELECT * FROM complaints WHERE id=%s AND student_id=%s",
        (complaint_id, session["user_id"]),
    )
    if not complaint:
        abort(404)
    return complaint


def save_upload(file):
    if not file or not file.filename:
        return None
    allowed = {"png", "jpg", "jpeg", "webp"}
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed:
        raise ValueError("Only PNG, JPG, JPEG, and WEBP images are allowed.")
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_dir = os.path.abspath(os.path.join(os.getcwd(), "instance", "uploads"))
    os.makedirs(upload_dir, exist_ok=True)
    file.save(os.path.join(upload_dir, filename))
    return filename


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    student_id = session["user_id"]
    stats = {
        "total": fetch_one("SELECT COUNT(*) count FROM complaints WHERE student_id=%s", (student_id,))["count"],
        "active": fetch_one("SELECT COUNT(*) count FROM complaints WHERE student_id=%s AND status NOT IN ('Completed','Rejected')", (student_id,))["count"],
        "completed": fetch_one("SELECT COUNT(*) count FROM complaints WHERE student_id=%s AND status='Completed'", (student_id,))["count"],
        "pending": fetch_one("SELECT COUNT(*) count FROM complaints WHERE student_id=%s AND status='Pending'", (student_id,))["count"],
    }
    complaints = fetch_all(
        "SELECT c.*,cat.name category_name FROM complaints c JOIN categories cat ON cat.id=c.category_id "
        "WHERE c.student_id=%s ORDER BY c.created_at DESC LIMIT 10", (student_id,)
    )
    return render_template("student/dashboard.html", stats=stats, complaints=complaints)


@student_bp.route("/complaints")
@role_required("student")
def complaints():
    status = request.args.get("status", "")
    query = ("SELECT c.*,cat.name category_name FROM complaints c JOIN categories cat ON cat.id=c.category_id "
             "WHERE c.student_id=%s")
    params = [session["user_id"]]
    if status:
        query += " AND c.status=%s"
        params.append(status)
    query += " ORDER BY c.created_at DESC"
    return render_template("student/complaints.html", complaints=fetch_all(query, tuple(params)))


@student_bp.route("/complaints/new", methods=["GET", "POST"])
@role_required("student")
@verify_csrf
def complaint_new():
    categories = fetch_all("SELECT * FROM categories WHERE is_active=TRUE ORDER BY name")
    hostels = fetch_all("SELECT * FROM hostels WHERE is_active=TRUE ORDER BY name")
    if request.method == "POST":
        try:
            photo = save_upload(request.files.get("damage_photo"))
        except ValueError as error:
            flash(str(error), "error")
            return render_template("student/complaint_form.html", categories=categories, hostels=hostels)
        required = ["category_id", "hostel_name", "block_name", "room_number", "title", "description"]
        if any(not request.form.get(field) for field in required):
            flash("Please complete all required fields.", "error")
            return render_template("student/complaint_form.html", categories=categories, hostels=hostels)
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """INSERT INTO complaints
                (student_id,category_id,hostel_name,block_name,room_number,title,description,damage_photo,priority,status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending')""",
                (session["user_id"], request.form["category_id"], request.form["hostel_name"],
                 request.form["block_name"], request.form["room_number"], request.form["title"].strip(),
                 request.form["description"].strip(), photo, request.form.get("priority", "Medium")),
            )
            complaint_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO complaint_status_history (complaint_id,status,remarks,changed_by) VALUES (%s,'Pending','Complaint submitted',%s)",
                (complaint_id, session["user_id"]),
            )
            conn.commit()
            flash("Maintenance complaint submitted.", "success")
            return redirect(url_for("student.complaint_detail", complaint_id=complaint_id))
        finally:
            cursor.close()
            conn.close()
    return render_template("student/complaint_form.html", categories=categories, hostels=hostels)


@student_bp.route("/complaints/<int:complaint_id>")
@role_required("student")
def complaint_detail(complaint_id):
    complaint = owned_complaint(complaint_id)
    category = fetch_one("SELECT name FROM categories WHERE id=%s", (complaint["category_id"],))
    complaint["category_name"] = category["name"] if category else ""
    history = fetch_all(
        "SELECT h.*,u.full_name changed_by_name FROM complaint_status_history h "
        "LEFT JOIN users u ON u.id=h.changed_by WHERE h.complaint_id=%s ORDER BY h.created_at",
        (complaint_id,),
    )
    feedback = fetch_one("SELECT * FROM feedback WHERE complaint_id=%s", (complaint_id,))
    return render_template("student/complaint_detail.html", complaint=complaint, history=history, feedback=feedback)


@student_bp.route("/complaints/<int:complaint_id>/feedback", methods=["POST"])
@role_required("student")
@verify_csrf
def feedback(complaint_id):
    complaint = owned_complaint(complaint_id)
    if complaint["status"] != "Completed":
        abort(403)
    rating = int(request.form.get("rating", 0))
    if rating not in range(1, 6):
        flash("Rating must be between 1 and 5.", "error")
        return redirect(url_for("student.complaint_detail", complaint_id=complaint_id))
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO feedback (complaint_id,student_id,rating,comments) VALUES (%s,%s,%s,%s)",
            (complaint_id, session["user_id"], rating, request.form.get("comments", "").strip()),
        )
        conn.commit()
        flash("Feedback submitted.", "success")
    except Exception:
        conn.rollback()
        flash("Feedback has already been submitted.", "error")
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for("student.complaint_detail", complaint_id=complaint_id))


@student_bp.route("/notifications")
@role_required("student")
def notifications():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET is_read=TRUE WHERE user_id=%s", (session["user_id"],))
    conn.commit()
    cursor.close()
    conn.close()
    items = fetch_all("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC", (session["user_id"],))
    return render_template("student/notifications.html", notifications=items)


@student_bp.route("/profile", methods=["GET", "POST"])
@role_required("student")
@verify_csrf
def profile():
    if request.method == "POST":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET full_name=%s,phone=%s,student_id=%s WHERE id=%s",
            (request.form.get("full_name"), request.form.get("phone"), request.form.get("student_id"), session["user_id"]),
        )
        conn.commit()
        cursor.close()
        conn.close()
        session["name"] = request.form.get("full_name")
        flash("Profile updated.", "success")
    return render_template("student/profile.html", user=fetch_one("SELECT * FROM users WHERE id=%s", (session["user_id"],)))


@student_bp.route("/uploads/<path:filename>")
@role_required("student")
def uploaded_file(filename):
    complaint = fetch_one(
        "SELECT id FROM complaints WHERE (damage_photo=%s OR completion_photo=%s) AND student_id=%s",
        (filename, filename, session["user_id"]),
    )
    if not complaint:
        abort(403)
    return send_from_directory(os.path.abspath(os.path.join(os.getcwd(), "instance", "uploads")), filename)
