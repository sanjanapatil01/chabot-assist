# src/routes/admin.py
import sqlite3
from datetime import datetime
from flask import render_template, jsonify, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, UserMixin, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func
from ..app import app, db, login_manager
from ..models import Sessions, Messages, Users

# ------------------------------
# ADMIN AUTHENTICATION (SQLite)
# ------------------------------

DATABASE = "admin_users.db"

def init_admin_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
                    password TEXT
                )''')
    conn.commit()
    conn.close()

init_admin_db()

class Admin(UserMixin):
    def __init__(self, id, username, password):
        self.id = id
        self.username = username
        self.password = password

@login_manager.user_loader
def load_user(admin_id):
    """Flask-Login: load admin from DB"""
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT id, username, password FROM admins WHERE id=?", (admin_id,))
    row = c.fetchone()
    conn.close()
    return Admin(*row) if row else None


# --- Admin Register ---
@app.route("/admin/register", methods=["GET", "POST"])
def admin_register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            flash("❌ Username and password required.", "error")
            return redirect(url_for("admin_register"))

        hashed_pw = generate_password_hash(password)
        try:
            conn = sqlite3.connect(DATABASE)
            c = conn.cursor()
            c.execute("INSERT INTO admins (username, password) VALUES (?, ?)", (username, hashed_pw))
            conn.commit()
            conn.close()
            flash("✅ Admin registered successfully. Please login.", "success")
            return redirect(url_for("admin_login"))
        except sqlite3.IntegrityError:
            flash("❌ Username already exists.", "error")

    return render_template("admin/register.html")


# --- Admin Login ---
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = sqlite3.connect(DATABASE)
        c = conn.cursor()
        c.execute("SELECT id, username, password FROM admins WHERE username=?", (username,))
        row = c.fetchone()
        conn.close()

        if row and check_password_hash(row[2], password):
            admin = Admin(*row)
            login_user(admin)
            flash("✅ Login successful!", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("❌ Invalid credentials", "error")

    return render_template("admin/login.html")


# --- Admin Logout ---
@app.route("/admin/logout")
@login_required
def admin_logout():
    logout_user()
    flash("Logged out successfully.", "success")
    return redirect(url_for("admin_login"))


# ------------------------------
# ADMIN DASHBOARD
# ------------------------------

@app.get("/admin/")
@login_required
def admin_dashboard():
    """Admin dashboard for monitoring chatbot usage"""
    total_sessions = Sessions.query.count()
    total_messages = Messages.query.count()
    active_sessions = Sessions.query.filter_by(is_active=True).count()
    total_users = Users.query.count()

    recent_messages = Messages.query.order_by(Messages.timestamp.desc()).limit(10).all()

    return render_template(
        "admin-dashboard/index.html",
        stats={
            "total_sessions": total_sessions,
            "total_messages": total_messages,
            "active_sessions": active_sessions,
            "total_users": total_users,
        },
        recent_messages=recent_messages,
        current_admin=current_user.username,  # to show who is logged in
    )


@app.get("/api/v1/admin/stats")
@login_required
def admin_stats():
    """API endpoint for admin statistics"""
    user_messages = Messages.query.filter_by(sender="user").count()
    bot_messages = Messages.query.filter_by(sender="bot").count()

    today = datetime.now().date()
    sessions_today = Sessions.query.filter(
        func.date(Sessions.created_at) == today
    ).count()

    return jsonify({
        "user_messages": user_messages,
        "bot_messages": bot_messages,
        "sessions_today": sessions_today,
        "total_conversations": Sessions.query.count(),
    })
