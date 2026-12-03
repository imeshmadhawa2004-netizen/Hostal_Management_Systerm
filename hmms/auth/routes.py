from urllib.parse import urlparse

import mysql.connector
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from hmms.db import get_db
from hmms.decorators import verify_csrf

auth_bp = Blueprint("auth", __name__, url_prefix="")


@auth_bp.route("/login", methods=["GET", "POST"])
@verify_csrf
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email=%s AND is_active=TRUE", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("auth/login.html")

        session.clear()
        session["csrf_token"] = __import__("secrets").token_urlsafe(32)
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        session["name"] = user["full_name"]
        flash("Welcome back!", "success")
        return redirect(url_for(user["role"] + ".dashboard"))
    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
@verify_csrf
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        student_id = request.form.get("student_id", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(full_name) < 2 or len(password) < 8:
            flash("Name must be at least 2 characters and password at least 8 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            conn = get_db()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO users (full_name,email,password_hash,role,student_id) VALUES (%s,%s,%s,'student',%s)",
                    (full_name, email, generate_password_hash(password), student_id),
                )
                conn.commit()
                flash("Registration successful. Please log in.", "success")
                return redirect(url_for("auth.login"))
            except mysql.connector.IntegrityError:
                conn.rollback()
                flash("An account with that email or student ID already exists.", "error")
            finally:
                cursor.close()
                conn.close()
    return render_template("auth/register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
