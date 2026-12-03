import os
import uuid

from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, session, url_for

from hmms.db import fetch_all, fetch_one, get_db
from hmms.decorators import role_required, verify_csrf
from hmms.services.maintenance import update_status

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def assigned_complaint(complaint_id):
    complaint = fetch_one(
        "SELECT c.*,cat.name category_name,u.full_name student_name,u.email student_email "
        "FROM complaints c JOIN assignments a ON a.complaint_id=c.id "
        "JOIN categories cat ON cat.id=c.category_id JOIN users u ON u.id=c.student_id "
        "WHERE c.id=%s AND a.staff_id=%s",
        (complaint_id, session["user_id"]),
    )
    if not complaint:
        abort(403)
    return complaint


@staff_bp.route("/dashboard")
@role_required("staff")
def dashboard():
    staff_id = session["user_id"]
    stats = {
        "assigned": fetch_one("SELECT COUNT(*) c FROM assignments WHERE staff_id=%s AND status='Assigned'", (staff_id,))["c"],
        "active": fetch_one("SELECT COUNT(*) c FROM complaints c JOIN assignments a ON a.complaint_id=c.id WHERE a.staff_id=%s AND c.status='In Progress'", (staff_id,))["c"],
        "completed": fetch_one("SELECT COUNT(*) c FROM complaints c JOIN assignments a ON a.complaint_id=c.id WHERE a.staff_id=%s AND c.status='Completed'", (staff_id,))["c"],
    }
    tasks = fetch_all(
        "SELECT c.*,cat.name category_name,u.full_name student_name FROM complaints c "
        "JOIN assignments a ON a.complaint_id=c.id JOIN categories cat ON cat.id=c.category_id "
        "JOIN users u ON u.id=c.student_id WHERE a.staff_id=%s ORDER BY c.updated_at DESC LIMIT 10",
        (staff_id,),
    )
    return render_template("staff/dashboard.html", stats=stats, tasks=tasks)


@staff_bp.route("/tasks")
@role_required("staff")
def tasks():
    status = request.args.get("status", "")
    query = ("SELECT c.*,cat.name category_name,u.full_name student_name,a.status assignment_status "
             "FROM complaints c JOIN assignments a ON a.complaint_id=c.id "
             "JOIN categories cat ON cat.id=c.category_id JOIN users u ON u.id=c.student_id "
             "WHERE a.staff_id=%s")
    params = [session["user_id"]]
    if status:
        query += " AND c.status=%s"; params.append(status)
    query += " ORDER BY c.updated_at DESC"
    return render_template("staff/tasks.html", tasks=fetch_all(query, tuple(params)))


@staff_bp.route("/tasks/<int:complaint_id>")
@role_required("staff")
def task_detail(complaint_id):
    complaint = assigned_complaint(complaint_id)
    history = fetch_all(
        "SELECT h.*,u.full_name changed_by_name FROM complaint_status_history h "
        "LEFT JOIN users u ON u.id=h.changed_by WHERE h.complaint_id=%s ORDER BY h.created_at",
        (complaint_id,),
    )
    return render_template("staff/task_detail.html", complaint=complaint, history=history)


@staff_bp.route("/tasks/<int:complaint_id>/accept", methods=["POST"])
@role_required("staff")
@verify_csrf
def accept_task(complaint_id):
    complaint = assigned_complaint(complaint_id)
    if complaint["status"] != "Assigned":
        flash("This task cannot be accepted in its current state.", "error")
        return redirect(url_for("staff.task_detail", complaint_id=complaint_id))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE assignments SET status='Accepted' WHERE complaint_id=%s AND staff_id=%s", (complaint_id, session["user_id"]))
    cursor.execute("UPDATE complaints SET accepted_at=CURRENT_TIMESTAMP WHERE id=%s", (complaint_id,))
    conn.commit()
    cursor.close()
    conn.close()
    update_status(complaint_id, "In Progress", "Maintenance task accepted and work started", {"accepted_at": complaint["accepted_at"]})
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE assignments SET status='In Progress' WHERE complaint_id=%s", (complaint_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Task accepted.", "success")
    return redirect(url_for("staff.task_detail", complaint_id=complaint_id))


@staff_bp.route("/tasks/<int:complaint_id>/progress", methods=["POST"])
@role_required("staff")
@verify_csrf
def progress(complaint_id):
    complaint = assigned_complaint(complaint_id)
    if complaint["status"] != "In Progress":
        flash("The task must be in progress.", "error")
        return redirect(url_for("staff.task_detail", complaint_id=complaint_id))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE complaints SET repair_notes=%s WHERE id=%s",
                   (request.form.get("repair_notes", "").strip(), complaint_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Repair notes saved.", "success")
    return redirect(url_for("staff.task_detail", complaint_id=complaint_id))


@staff_bp.route("/tasks/<int:complaint_id>/complete", methods=["POST"])
@role_required("staff")
@verify_csrf
def complete(complaint_id):
    complaint = assigned_complaint(complaint_id)
    if complaint["status"] != "In Progress":
        flash("The task must be in progress before completion.", "error")
        return redirect(url_for("staff.task_detail", complaint_id=complaint_id))
    notes = request.form.get("repair_notes", "").strip()
    if not notes:
        flash("Repair notes are required.", "error")
        return redirect(url_for("staff.task_detail", complaint_id=complaint_id))
    completion_photo = None
    file = request.files.get("completion_photo")
    if file and file.filename:
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in {"png", "jpg", "jpeg", "webp"}:
            flash("Invalid completion photo format.", "error")
            return redirect(url_for("staff.task_detail", complaint_id=complaint_id))
        completion_photo = f"{uuid.uuid4().hex}.{ext}"
        directory = os.path.abspath(os.path.join(os.getcwd(), "instance", "uploads"))
        os.makedirs(directory, exist_ok=True)
        file.save(os.path.join(directory, completion_photo))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE complaints SET repair_notes=%s,completion_photo=%s WHERE id=%s",
                   (notes, completion_photo, complaint_id))
    conn.commit()
    cursor.close()
    conn.close()
    update_status(complaint_id, "Completed", "Repair completed", {"repair_notes": notes, "completed": True})
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE assignments SET status='Completed' WHERE complaint_id=%s", (complaint_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Maintenance repair marked complete.", "success")
    return redirect(url_for("staff.task_detail", complaint_id=complaint_id))


@staff_bp.route("/notifications")
@role_required("staff")
def notifications():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET is_read=TRUE WHERE user_id=%s", (session["user_id"],))
    conn.commit()
    cursor.close()
    conn.close()
    items = fetch_all("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC", (session["user_id"],))
    return render_template("staff/notifications.html", notifications=items)


@staff_bp.route("/profile", methods=["GET", "POST"])
@role_required("staff")
@verify_csrf
def profile():
    if request.method == "POST":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET full_name=%s,phone=%s WHERE id=%s",
                       (request.form.get("full_name"), request.form.get("phone"), session["user_id"]))
        conn.commit()
        cursor.close()
        conn.close()
        session["name"] = request.form.get("full_name")
        flash("Profile updated.", "success")
    return render_template("staff/profile.html", user=fetch_one("SELECT * FROM users WHERE id=%s", (session["user_id"],)))
