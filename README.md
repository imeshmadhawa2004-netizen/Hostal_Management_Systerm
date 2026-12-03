# Hostel Maintenance Management System (HMMS)

HMMS is a Flask, Jinja2, Vanilla JavaScript, and MySQL/MariaDB full-stack application for managing university hostel maintenance complaints.

## Features

- Student registration, login, complaint submission, photo uploads, complaint tracking, notifications, profiles, and feedback
- Admin/warden complaint review, approval/rejection, staff assignment, priority control, user/category/hostel management, reports, CSV export, and feedback
- Maintenance staff task acceptance, progress notes, completion photos, repair completion, notifications, and profile management
- Role-based authorization, CSRF checks, password hashing, secure uploads, status history, and MySQL transactions

## Requirements

- Windows 10/11
- Python 3.10 or newer
- XAMPP with Apache and MySQL/MariaDB
- VS Code

## Installation

1. Start XAMPP and run MySQL.
2. Open phpMyAdmin at `http://localhost/phpmyadmin`.
3. Import `database/schema.sql`, then `database/seed.sql`.
4. Open a PowerShell terminal in the project folder.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Configure `.env` for the MySQL instance you intend to use. The blank `DB_PASSWORD` is correct only when that MySQL server's `root` account has no password. Never reset a password as a troubleshooting shortcut.

```text
SECRET_KEY=use-a-long-random-development-secret
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=hostel_maintenance_db
```

Verify the selected server and all required tables without changing data:

```powershell
python scripts\check_database.py
```

If another MySQL service already occupies port 3306, do not stop it or change its password without authorization. Either configure `.env` to point to the intended running server, or assign XAMPP a free port in `C:\xampp\mysql\bin\my.ini` and in `.env`, then start XAMPP MySQL and import the schema into that instance.

Create demo accounts:

```powershell
python scripts\create_demo_users.py
```

Start the application:

```powershell
python app.py
```

Open `http://127.0.0.1:5000`.

## Demo Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@hmms.test | Admin@123 |
| Student | student@hmms.test | Student@123 |
| Maintenance Staff | staff@hmms.test | Staff@123 |

Change demo credentials before deployment.

## Testing

```powershell
pytest -q
```

The database test skips when XAMPP/MySQL is unavailable. Import the schema and seed files before running database-backed testing.

## Troubleshooting

- **Access denied for MySQL:** verify `.env` database credentials and XAMPP MySQL status.
- **Unknown database:** import `database/schema.sql`.
- **Module not found:** activate `.venv` and run `pip install -r requirements.txt`.
- **Port already in use:** set `FLASK_PORT=5001` in `.env`.
- **Upload rejected:** use PNG, JPG, JPEG, or WEBP under 5 MB.
- **403 Forbidden:** sign out and sign in with a role permitted to view the route.
