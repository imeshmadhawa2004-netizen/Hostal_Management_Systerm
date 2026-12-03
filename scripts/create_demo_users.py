import os
import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

conn = mysql.connector.connect(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "hostel_maintenance_db"),
)
cursor = conn.cursor()

accounts = [
    ("HMMS Administrator", "admin@hmms.test", "Admin@123", "admin", None),
    ("Demo Student", "student@hmms.test", "Student@123", "student", "STU-1001"),
    ("Demo Maintenance Staff", "staff@hmms.test", "Staff@123", "staff", None),
]

for name, email, password, role, student_id in accounts:
    cursor.execute(
        """INSERT INTO users (full_name,email,password_hash,role,student_id)
           VALUES (%s,%s,%s,%s,%s)
           ON DUPLICATE KEY UPDATE full_name=VALUES(full_name),
                                   password_hash=VALUES(password_hash),
                                   role=VALUES(role),
                                   student_id=VALUES(student_id),
                                   is_active=TRUE""",
        (name, email, generate_password_hash(password), role, student_id),
    )

conn.commit()
cursor.close()
conn.close()
print("Demo accounts created or updated.")
