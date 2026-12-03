import os
import sys

import mysql.connector
from dotenv import load_dotenv

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

database_name = os.getenv("DB_NAME", "hostel_maintenance_db")
settings = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "connection_timeout": 5,
    "charset": "utf8mb4",
}

try:
    connection = mysql.connector.connect(**settings)
except mysql.connector.Error as error:
    print(
        f"Connection failed: MySQL error {error.errno} ({error.sqlstate}). "
        f"Check DB_HOST, DB_PORT, DB_USER, and DB_PASSWORD in {os.path.join(PROJECT_ROOT, '.env')}."
    )
    sys.exit(1)

try:
    cursor = connection.cursor()
    cursor.execute("SELECT VERSION()")
    version = cursor.fetchone()[0]
    cursor.execute("SHOW DATABASES")
    databases = {row[0] for row in cursor.fetchall()}
    if database_name not in databases:
        print(
            f"Connected to MySQL/MariaDB {version}, but database '{database_name}' does not exist. "
            "Import database/schema.sql; it creates the missing database and tables."
        )
        sys.exit(2)
    cursor.execute(f"USE `{database_name.replace('`', '``')}`")
    current_database = database_name
    cursor.execute("SHOW TABLES")
    tables = {row[0] for row in cursor.fetchall()}
    required = {
        "users", "hostels", "blocks", "rooms", "categories", "complaints",
        "assignments", "complaint_status_history", "notifications", "feedback",
    }
    missing = required - tables
    print(f"Connected to MySQL/MariaDB {version}; database: {current_database}.")
    if missing:
        print("Missing tables: " + ", ".join(sorted(missing)))
        print("Import database/schema.sql before using the application.")
        sys.exit(2)
    print(f"All required tables exist ({len(required)} checked).")
finally:
    cursor.close()
    connection.close()
