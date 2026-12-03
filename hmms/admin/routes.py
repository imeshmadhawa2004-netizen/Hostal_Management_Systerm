import csv
import io

import mysql.connector
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from hmms.db import fetch_all, fetch_one, get_db
from hmms.decorators import role_required, verify_csrf
from hmms.services.maintenance import update_status

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    stats = {
        "students": fetch_one("SELECT COUNT(*) c FROM users WHERE role='student'")["c"],
        "staff": fetch_one("SELECT COUNT(*) c FROM users WHERE role='staff'")["c"],
        "complaints": fetch_one("SELECT COUNT(*) c FROM complaints")["c"],
        "pending": fetch_one("SELECT COUNT(*) c FROM complaints WHERE status='Pending'")["c"],
        "active": fetch_one("SELECT COUNT(*) c FROM complaints WHERE status IN ('Approved','Assigned','In Progress')")["c"],
        "completed": fetch_one("SELECT COUNT(*) c FROM complaints WHERE status='Completed'")["c"],
    }
    recent = fetch_all(
        "SELECT c.*,u.full_name student_name,cat.name category_name FROM complaints c "
        "JOIN users u ON u.id=c.student_id JOIN categories cat ON cat.id=c.category_id ORDER BY c.created_at DESC LIMIT 8"
    )
    status_counts = fetch_all("SELECT status,COUNT(*) count FROM complaints GROUP BY status")
    return render_template("admin/dashboard.html", stats=stats, recent=recent, status_counts=status_counts)


@admin_bp.route("/complaints")
@role_required("admin")
def complaints():
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    search = request.args.get("q", "").strip()
    query = ("SELECT c.*,u.full_name student_name,cat.name category_name,a.staff_id,st.full_name staff_name "
             "FROM complaints c JOIN users u ON u.id=c.student_id JOIN categories cat ON cat.id=c.category_id "
             "LEFT JOIN assignments a ON a.complaint_id=c.id LEFT JOIN users st ON st.id=a.staff_id WHERE 1=1")
    params = []
    if status:
        query += " AND c.status=%s"; params.append(status)
    if priority:
        query += " AND c.priority=%s"; params.append(priority)
    if search:
        query += " AND (c.title LIKE %s OR c.hostel_name LIKE %s OR u.full_name LIKE %s)"
        term = f"%{search}%"; params.extend([term, term, term])
    query += " ORDER BY c.created_at DESC"
    staff = fetch_all("SELECT id,full_name FROM users WHERE role='staff' AND is_active=TRUE ORDER BY full_name")
    return render_template("admin/complaints.html", complaints=fetch_all(query, tuple(params)), staff=staff)


@admin_bp.route("/complaints/<int:complaint_id>")
@role_required("admin")
def complaint_detail(complaint_id):
    complaint = fetch_one(
        "SELECT c.*,u.full_name student_name,u.email student_email,cat.name category_name "
        "FROM complaints c JOIN users u ON u.id=c.student_id JOIN categories cat ON cat.id=c.category_id WHERE c.id=%s",
        (complaint_id,),
    )
    if not complaint:
        abort(404)
    history = fetch_all(
        "SELECT h.*,u.full_name changed_by_name FROM complaint_status_history h LEFT JOIN users u ON u.id=h.changed_by "
        "WHERE h.complaint_id=%s ORDER BY h.created_at", (complaint_id,)
    )
    staff = fetch_all("SELECT id,full_name FROM users WHERE role='staff' AND is_active=TRUE ORDER BY full_name")
    assignment = fetch_one("SELECT a.*,u.full_name staff_name FROM assignments a JOIN users u ON u.id=a.staff_id WHERE complaint_id=%s", (complaint_id,))
    return render_template("admin/complaint_detail.html", complaint=complaint, history=history, staff=staff, assignment=assignment)


@admin_bp.route("/complaints/<int:complaint_id>/review", methods=["POST"])
@role_required("admin")
@verify_csrf
def review(complaint_id):
    action = request.form.get("action")
    priority = request.form.get("priority")
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT status FROM complaints WHERE id=%s", (complaint_id,))
    complaint = cursor.fetchone()
    cursor.close()
    conn.close()
    if not complaint:
        abort(404)
    if complaint["status"] != "Pending":
        flash("Only pending complaints can be reviewed.", "error")
        return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE complaints SET priority=%s WHERE id=%s", (priority, complaint_id))
        conn.commit()
        cursor.close()
        conn.close()
        if action == "approve":
            update_status(complaint_id, "Approved", "Complaint approved")
        elif action == "reject":
            reason = request.form.get("rejection_reason", "").strip()
            if not reason:
                flash("A rejection reason is required.", "error")
                return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("UPDATE complaints SET rejection_reason=%s WHERE id=%s", (reason, complaint_id))
            conn.commit()
            cursor.close()
            conn.close()
            update_status(complaint_id, "Rejected", reason, {"rejection_reason": reason})
        else:
            flash("Invalid review action.", "error")
            return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
        flash("Complaint review saved.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))


@admin_bp.route("/complaints/<int:complaint_id>/assign", methods=["POST"])
@role_required("admin")
@verify_csrf
def assign(complaint_id):
    staff_id = request.form.get("staff_id")
    if not staff_id:
        flash("Select a maintenance staff member.", "error")
        return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT status FROM complaints WHERE id=%s", (complaint_id,))
    complaint = cursor.fetchone()
    cursor.close()
    conn.close()
    if not complaint or complaint["status"] != "Approved":
        flash("Only approved complaints can be assigned.", "error")
        return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO assignments (complaint_id,staff_id,assigned_by,status) VALUES (%s,%s,%s,'Assigned')",
            (complaint_id, staff_id, session["user_id"]),
        )
        conn.commit()
        cursor.close()
        conn.close()
        update_status(complaint_id, "Assigned", "Complaint assigned to maintenance staff")
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT title FROM complaints WHERE id=%s", (complaint_id,))
        title = cursor.fetchone()[0]
        cursor.execute(
            "INSERT INTO notifications (user_id,complaint_id,title,message) VALUES (%s,%s,'New maintenance task',%s)",
            (staff_id, complaint_id, f"You have been assigned complaint: {title}"),
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Complaint assigned successfully.", "success")
    except mysql.connector.IntegrityError:
        flash("This complaint is already assigned or the staff member is invalid.", "error")
    return redirect(url_for("admin.complaint_detail", complaint_id=complaint_id))


@admin_bp.route("/students")
@role_required("admin")
def students():
    return render_template("admin/users.html", users=fetch_all(
        "SELECT * FROM users WHERE role='student' ORDER BY created_at DESC"
    ), role="student")


@admin_bp.route("/staff")
@role_required("admin")
def staff():
    return render_template("admin/users.html", users=fetch_all(
        "SELECT * FROM users WHERE role='staff' ORDER BY created_at DESC"
    ), role="staff")


@admin_bp.route("/users/new", methods=["POST"])
@role_required("admin")
@verify_csrf
def user_new():
    role = request.form.get("role")
    if role not in {"student", "staff"}:
        abort(403)
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (full_name,email,password_hash,role,phone,student_id,is_active) VALUES (%s,%s,%s,%s,%s,%s,TRUE)",
            (request.form["full_name"].strip(), request.form["email"].strip().lower(),
             generate_password_hash(request.form["password"]), role,
             request.form.get("phone"), request.form.get("student_id") or None),
        )
        conn.commit()
        flash("Account created.", "success")
    except mysql.connector.IntegrityError:
        conn.rollback()
        flash("Email or student ID already exists.", "error")
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for("admin.staff" if role == "staff" else "admin.students"))


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
@verify_csrf
def user_toggle(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_active=NOT is_active WHERE id=%s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Account status updated.", "success")
    return redirect(request.referrer or url_for("admin.dashboard"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@role_required("admin")
@verify_csrf
def categories():
    if request.method == "POST":
        conn = get_db()
        cursor = conn.cursor()
        if request.form.get("category_id"):
            cursor.execute(
                "UPDATE categories SET name=%s,description=%s,is_active=%s WHERE id=%s",
                (request.form["name"], request.form.get("description"), bool(request.form.get("is_active")), request.form["category_id"]),
            )
        else:
            cursor.execute("INSERT INTO categories (name,description,is_active) VALUES (%s,%s,TRUE)",
                           (request.form["name"], request.form.get("description")))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Maintenance category saved.", "success")
    return render_template("admin/categories.html", categories=fetch_all("SELECT * FROM categories ORDER BY name"))


@admin_bp.route("/hostels", methods=["GET", "POST"])
@role_required("admin")
@verify_csrf
def hostels():
    if request.method == "POST":
        conn = get_db()
        cursor = conn.cursor()
        action = request.form.get("action")
        if action == "add_block":
            cursor.execute("INSERT INTO blocks (hostel_id,name,is_active) VALUES (%s,%s,TRUE)",
                           (request.form["hostel_id"], request.form["block_name"]))
        elif action == "add_room":
            cursor.execute("INSERT INTO rooms (block_id,room_number,capacity,is_active) VALUES (%s,%s,%s,TRUE)",
                           (request.form["block_id"], request.form["room_number"], request.form.get("capacity", 1)))
        else:
            cursor.execute("INSERT INTO hostels (name,address,is_active) VALUES (%s,%s,TRUE)",
                           (request.form["name"], request.form.get("address")))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Hostel created.", "success")
    return render_template("admin/hostels.html",
                           hostels=fetch_all("SELECT h.*,COUNT(DISTINCT b.id) block_count FROM hostels h LEFT JOIN blocks b ON b.hostel_id=h.id GROUP BY h.id"),
                           blocks=fetch_all("SELECT b.*,h.name hostel_name FROM blocks b JOIN hostels h ON h.id=b.hostel_id ORDER BY h.name,b.name"))


@admin_bp.route("/feedback")
@role_required("admin")
def feedback():
    items = fetch_all(
        "SELECT f.*,c.title,u.full_name student_name FROM feedback f "
        "JOIN complaints c ON c.id=f.complaint_id JOIN users u ON u.id=f.student_id ORDER BY f.created_at DESC"
    )
    return render_template("admin/feedback.html", feedback=items)


@admin_bp.route("/notifications")
@role_required("admin")
def notifications():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET is_read=TRUE WHERE user_id=%s", (session["user_id"],))
    conn.commit()
    cursor.close()
    conn.close()
    items = fetch_all("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC", (session["user_id"],))
    return render_template("admin/notifications.html", notifications=items)


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    return render_template("admin/reports.html",
                           status=fetch_all("SELECT status,COUNT(*) count FROM complaints GROUP BY status"),
                           category=fetch_all("SELECT cat.name,COUNT(*) count FROM complaints c JOIN categories cat ON cat.id=c.category_id GROUP BY cat.id"),
                           priority=fetch_all("SELECT priority,COUNT(*) count FROM complaints GROUP BY priority"))


@admin_bp.route("/reports/export")
@role_required("admin")
def export_report():
    rows = fetch_all(
        "SELECT c.id,c.title,u.full_name student_name,c.hostel_name,c.block_name,c.room_number,"
        "cat.name category_name,c.priority,c.status,c.created_at,c.completed_at "
        "FROM complaints c JOIN users u ON u.id=c.student_id JOIN categories cat ON cat.id=c.category_id ORDER BY c.id"
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID","Title","Student","Hostel","Block","Room","Category","Priority","Status","Created","Completed"])
    for row in rows:
        writer.writerow([row["id"],row["title"],row["student_name"],row["hostel_name"],row["block_name"],row["room_number"],row["category_name"],row["priority"],row["status"],row["created_at"],row["completed_at"]])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=hmms-maintenance-report.csv"})
