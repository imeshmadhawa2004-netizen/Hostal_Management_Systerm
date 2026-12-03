import mysql.connector
from flask import session

from hmms.db import get_db


VALID_TRANSITIONS = {
    "Pending": {"Approved", "Rejected"},
    "Approved": {"Assigned", "Rejected"},
    "Assigned": {"In Progress", "Rejected"},
    "In Progress": {"Completed"},
    "Completed": set(),
    "Rejected": set(),
}


def update_status(complaint_id, new_status, remarks=None, extra=None):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT status, student_id FROM complaints WHERE id=%s FOR UPDATE", (complaint_id,))
        complaint = cursor.fetchone()
        if not complaint:
            raise ValueError("Complaint not found.")
        old_status = complaint["status"]
        if new_status not in VALID_TRANSITIONS.get(old_status, set()):
            raise ValueError(f"Cannot change status from {old_status} to {new_status}.")

        cursor.execute(
            "UPDATE complaints SET status=%s, rejection_reason=%s, repair_notes=%s,"
            " accepted_at=COALESCE(%s,accepted_at),"
            " completed_at=CASE WHEN %s=TRUE THEN CURRENT_TIMESTAMP ELSE completed_at END,"
            " updated_at=CURRENT_TIMESTAMP WHERE id=%s",
            (
                new_status,
                (extra or {}).get("rejection_reason"),
                (extra or {}).get("repair_notes"),
                (extra or {}).get("accepted_at"),
                bool((extra or {}).get("completed")),
                complaint_id,
            ),
        )
        cursor.execute(
            "INSERT INTO complaint_status_history (complaint_id,status,remarks,changed_by) VALUES (%s,%s,%s,%s)",
            (complaint_id, new_status, remarks, session.get("user_id")),
        )

        if new_status in {"Approved", "Rejected", "Assigned", "In Progress", "Completed"}:
            messages = {
                "Approved": ("Complaint approved", "Your complaint has been approved."),
                "Rejected": ("Complaint rejected", "Your complaint was rejected."),
                "Assigned": ("Maintenance staff assigned", "Your complaint has been assigned to staff."),
                "In Progress": ("Repair started", "Maintenance work has started."),
                "Completed": ("Repair completed", "Your complaint repair is complete."),
            }
            title, message = messages[new_status]
            cursor.execute(
                "INSERT INTO notifications (user_id,complaint_id,title,message) VALUES (%s,%s,%s,%s)",
                (complaint["student_id"], complaint_id, title, message),
            )

        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
