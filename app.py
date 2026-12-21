import os
from functools import wraps
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

MAX_MENTEES = 20


def get_db():
    return pymysql.connect(
        host=app.config["DB_HOST"],
        port=int(app.config["DB_PORT"]),
        user=app.config["DB_USER"],
        password=app.config["DB_PASSWORD"],
        database=app.config["DB_NAME"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def ensure_notifications_table(cur):
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            student_id INT NOT NULL,
            sender_id INT NOT NULL,
            sender_role VARCHAR(20) NOT NULL,
            message TEXT NOT NULL,
            is_read BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def role_required(required_role):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please sign in to access your dashboard.", "warning")
                return redirect(url_for("login"))
            if session.get("role") != required_role:
                abort(403)
            return f(*args, **kwargs)
        return wrapped
    return decorator


def compute_match_score(student_skills, mentor_skills, s_interests=None, m_interests=None, s_goal=None, m_focus=None):
    # Primary: structured skills tables
    s_set = set(x.strip().lower() for x in student_skills if x.strip())
    m_set = set(x.strip().lower() for x in mentor_skills if x.strip())

    # Fallback: parse comma-separated skills/expertise if tables are empty
    if not s_set and s_interests:
        s_set = set(x.strip().lower() for x in s_interests.split(",") if x.strip())
    if not m_set and m_interests:
        m_set = set(x.strip().lower() for x in m_interests.split(",") if x.strip())

    matched_skills = sorted(s_set & m_set)
    skill_score = (len(matched_skills) / len(s_set)) * 100 if s_set else 0

    total = round(skill_score, 1)
    return round(skill_score, 1), 0, 0, total, matched_skills


@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html", user_role=session.get("role")), 403


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for(f"{session['role']}_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE email = %s", (email,))
                user = cur.fetchone()
                if not user or not check_password_hash(user["password_hash"], password):
                    flash("Invalid email or password.", "danger")
                    return render_template("login.html")
                if not user["is_active"]:
                    flash("Your account has been deactivated. Contact Admin.", "danger")
                    return render_template("login.html")

                cur.execute("UPDATE users SET last_login = %s WHERE id = %s", (datetime.now(), user["id"]))
                session["user_id"] = user["id"]
                session["full_name"] = user["full_name"]
                session["email"] = user["email"]
                session["role"] = user["role"]
                flash(f"Welcome back, {user['full_name']}!", "success")
                return redirect(url_for(f"{user['role']}_dashboard"))
        finally:
            conn.close()

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if role not in ("student", "mentor"):
            role = "student"

        if not full_name or not email or len(password) < 6:
            flash("Please fill all fields (password min 6 chars).", "danger")
            return render_template("register.html")

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE email = %s", (email,))
                if cur.fetchone():
                    flash("Email is already registered.", "warning")
                    return render_template("register.html")

                pw_hash = generate_password_hash(password)
                cur.execute(
                    "INSERT INTO users (full_name, email, password_hash, role, streak_days) VALUES (%s, %s, %s, %s, 1)",
                    (full_name, email, pw_hash, role),
                )
                uid = cur.lastrowid
                if role == "student":
                    cur.execute(
                        "INSERT INTO student_profiles (user_id, interests, learning_level, career_goal) VALUES (%s, %s, 'Beginner', %s)",
                        (uid, request.form.get("interests", ""), request.form.get("career_goal", "")),
                    )
                else:
                    cur.execute(
                        "INSERT INTO mentor_profiles (user_id, expertise_areas, interests, career_focus, years_experience) VALUES (%s, %s, %s, %s, %s)",
                        (uid, request.form.get("interests", ""), request.form.get("interests", ""),
                         request.form.get("career_goal", ""), int(request.form.get("experience", 2) or 2)),
                    )

                flash("Account created successfully! Please sign in.", "success")
                return redirect(url_for("login"))
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out safely.", "info")
    return redirect(url_for("index"))


# ==================== STUDENT ROUTES ====================
@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    sid = session["user_id"]
    conn = get_db()
    try:
        with conn.cursor() as cur:
            ensure_notifications_table(cur)
            cur.execute("SELECT * FROM users WHERE id = %s", (sid,))
            user = cur.fetchone()
            cur.execute("SELECT * FROM student_profiles WHERE user_id = %s", (sid,))
            profile = cur.fetchone() or {}
            cur.execute(
                "SELECT s.name FROM skills s JOIN student_skills ss ON s.id = ss.skill_id WHERE ss.student_id = %s",
                (sid,),
            )
            student_skills = [r["name"] for r in cur.fetchall()]

            cur.execute(
                "SELECT u.id, u.full_name, u.email, mp.company_title, mp.expertise_areas, "
                "(SELECT COUNT(*) FROM mentorship_connections mc2 WHERE mc2.mentor_id = u.id AND mc2.status = 'Active') AS mentee_count "
                "FROM mentorship_connections mc "
                "JOIN users u ON mc.mentor_id = u.id "
                "LEFT JOIN mentor_profiles mp ON u.id = mp.user_id "
                "WHERE mc.student_id = %s AND mc.status = 'Active' LIMIT 1",
                (sid,),
            )
            assigned_mentor = cur.fetchone()

            matched_mentors = []
            if not assigned_mentor:
                cur.execute(
                    "SELECT u.id, u.full_name, u.email, mp.expertise_areas, mp.interests, "
                    "mp.career_focus, mp.years_experience, mp.company_title, mp.availability, "
                    "(SELECT COUNT(*) FROM mentorship_connections mc WHERE mc.mentor_id = u.id AND mc.status = 'Active') AS mentee_count "
                    "FROM users u JOIN mentor_profiles mp ON u.id = mp.user_id "
                    "WHERE u.role = 'mentor' AND u.is_active = TRUE"
                )
                mentors = cur.fetchall()
                for m in mentors:
                    cur.execute(
                        "SELECT s.name FROM skills s JOIN mentor_skills ms ON s.id = ms.skill_id WHERE ms.mentor_id = %s",
                        (m["id"],),
                    )
                    m_skills = [r["name"] for r in cur.fetchall()]
                    sk, it, gl, tot, shared = compute_match_score(
                        student_skills,
                        m_skills,
                        s_interests=profile.get("interests", ""),
                        m_interests=f"{m.get('expertise_areas', '')},{m.get('interests', '')}",
                    )
                    m["skills"] = m_skills
                    m["shared_skills"] = [s.title() for s in shared]
                    m["skill_score"] = sk
                    m["interest_score"] = it
                    m["goal_score"] = gl
                    m["match_score"] = tot
                    m["is_full"] = (m["mentee_count"] or 0) >= MAX_MENTEES
                    matched_mentors.append(m)
                matched_mentors.sort(key=lambda x: x["match_score"], reverse=True)

            cur.execute(
                "SELECT t.*, u.full_name AS mentor_name, "
                "(SELECT COUNT(*) FROM mentorship_connections mc WHERE mc.mentor_id = u.id AND mc.status = 'Active') AS mentor_count "
                "FROM tasks t JOIN users u ON t.mentor_id = u.id WHERE t.student_id = %s ORDER BY t.deadline ASC",
                (sid,),
            )
            tasks = cur.fetchall()

            cur.execute("SELECT * FROM proof_of_work WHERE student_id = %s ORDER BY submitted_at DESC", (sid,))
            submissions = cur.fetchall()

            cur.execute(
                "SELECT mr.*, u.full_name AS mentor_name FROM mentor_requests mr "
                "JOIN users u ON mr.mentor_id = u.id WHERE mr.student_id = %s ORDER BY mr.created_at DESC",
                (sid,),
            )
            requests_list = cur.fetchall()

            cur.execute(
                "SELECT n.*, u.full_name AS sender_name FROM notifications n "
                "JOIN users u ON n.sender_id = u.id "
                "WHERE n.student_id = %s AND n.is_read = FALSE ORDER BY n.created_at DESC",
                (sid,),
            )
            alerts = cur.fetchall()

            done_count = sum(1 for t in tasks if t["status"] == "Completed")
            pending_count = sum(1 for t in tasks if t["status"] in ("Pending", "Submitted", "Overdue"))
            pct = int((done_count / len(tasks)) * 100) if tasks else 0

            return render_template(
                "student_dashboard.html",
                user=user, profile=profile, student_skills=student_skills,
                assigned_mentor=assigned_mentor,
                mentors=matched_mentors, tasks=tasks, submissions=submissions,
                requests_list=requests_list, alerts=alerts,
                done_count=done_count, pending_count=pending_count,
                completion_pct=pct, max_mentees=MAX_MENTEES,
            )
    finally:
        conn.close()


@app.route("/student/request-mentor/<int:mentor_id>", methods=["POST"])
@role_required("student")
def request_mentor(mentor_id):
    sid = session["user_id"]
    msg = request.form.get("message", "I would love to learn from you!")
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM mentorship_connections WHERE student_id = %s AND status = 'Active'",
                (sid,),
            )
            if cur.fetchone():
                flash("You already have an assigned mentor.", "warning")
                return redirect(url_for("student_dashboard"))

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM mentorship_connections WHERE mentor_id = %s AND status = 'Active'",
                (mentor_id,),
            )
            if cur.fetchone()["cnt"] >= MAX_MENTEES:
                flash(f"This mentor has reached the maximum limit of {MAX_MENTEES} students.", "danger")
                return redirect(url_for("student_dashboard"))

            cur.execute(
                "INSERT INTO mentor_requests (student_id, mentor_id, message) VALUES (%s, %s, %s)",
                (sid, mentor_id, msg),
            )
            flash("Mentorship request sent!", "success")
    finally:
        conn.close()
    return redirect(url_for("student_dashboard"))


@app.route("/student/submit-pow", methods=["POST"])
@role_required("student")
def submit_pow():
    sid = session["user_id"]
    task_id = request.form.get("task_id") or None
    title = request.form.get("title", "").strip()
    github_url = request.form.get("github_url", "").strip()
    live_url = request.form.get("live_url", "").strip()
    description = request.form.get("description", "").strip()
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO proof_of_work (task_id, student_id, title, github_url, live_url, description, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, 'Submitted')",
                (task_id, sid, title, github_url, live_url, description),
            )
            if task_id:
                cur.execute(
                    "UPDATE tasks SET status = 'Submitted' WHERE id = %s AND student_id = %s",
                    (task_id, sid),
                )
            flash("Proof of Work submitted for mentor review!", "success")
    finally:
        conn.close()
    return redirect(url_for("student_dashboard"))


@app.route("/student/dismiss-alert/<int:alert_id>", methods=["POST"])
@role_required("student")
def dismiss_alert(alert_id):
    sid = session["user_id"]
    conn = get_db()
    try:
        with conn.cursor() as cur:
            ensure_notifications_table(cur)
            cur.execute(
                "UPDATE notifications SET is_read = TRUE WHERE id = %s AND student_id = %s",
                (alert_id, sid),
            )
    finally:
        conn.close()
    return redirect(url_for("student_dashboard"))


# ==================== MENTOR ROUTES ====================
@app.route("/mentor/dashboard")
@role_required("mentor")
def mentor_dashboard():
    mid = session["user_id"]
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE id = %s", (mid,))
            user = cur.fetchone()
            cur.execute("SELECT * FROM mentor_profiles WHERE user_id = %s", (mid,))
            profile = cur.fetchone() or {}

            cur.execute(
                "SELECT mr.*, u.full_name AS student_name, u.email AS student_email "
                "FROM mentor_requests mr JOIN users u ON mr.student_id = u.id "
                "WHERE mr.mentor_id = %s AND mr.status = 'Pending' ORDER BY mr.created_at DESC",
                (mid,),
            )
            incoming_requests = cur.fetchall()

            cur.execute(
                "SELECT u.id, u.full_name, u.email, u.streak_days, u.last_login, "
                "sp.learning_level, sp.progress_percent "
                "FROM mentorship_connections mc JOIN users u ON mc.student_id = u.id "
                "LEFT JOIN student_profiles sp ON u.id = sp.user_id "
                "WHERE mc.mentor_id = %s AND mc.status = 'Active'",
                (mid,),
            )
            students = cur.fetchall()

            now = datetime.now()
            inactive_students = []
            for s in students:
                last_login = s.get("last_login")
                days_inactive = (now - last_login).days if last_login else 99
                if days_inactive >= 7 or (s.get("streak_days") or 0) == 0:
                    s["days_inactive"] = days_inactive
                    inactive_students.append(s)

            cur.execute(
                "SELECT p.*, u.full_name AS student_name FROM proof_of_work p "
                "JOIN mentorship_connections mc ON p.student_id = mc.student_id "
                "JOIN users u ON p.student_id = u.id "
                "WHERE mc.mentor_id = %s ORDER BY p.submitted_at DESC",
                (mid,),
            )
            submissions = cur.fetchall()

            top_performers = sorted(students, key=lambda s: s.get("progress_percent") or 0, reverse=True)

            return render_template(
                "mentor_dashboard.html",
                user=user, profile=profile,
                incoming_requests=incoming_requests,
                students=students, inactive_students=inactive_students,
                submissions=submissions, top_performers=top_performers,
                mentee_count=len(students), max_mentees=MAX_MENTEES,
            )
    finally:
        conn.close()


@app.route("/mentor/request/<int:req_id>/<action>", methods=["POST"])
@role_required("mentor")
def handle_request(req_id, action):
    mid = session["user_id"]
    if action not in ("accept", "reject"):
        abort(400)
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM mentor_requests WHERE id = %s AND mentor_id = %s", (req_id, mid))
            req = cur.fetchone()
            if not req:
                abort(404)

            if action == "accept":
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM mentorship_connections WHERE mentor_id = %s AND status = 'Active'",
                    (mid,),
                )
                if cur.fetchone()["cnt"] >= MAX_MENTEES:
                    flash(f"Cannot accept: you have reached the {MAX_MENTEES}-student limit.", "danger")
                    return redirect(url_for("mentor_dashboard"))

                cur.execute(
                    "SELECT id FROM mentorship_connections WHERE student_id = %s AND status = 'Active'",
                    (req["student_id"],),
                )
                if cur.fetchone():
                    cur.execute("UPDATE mentor_requests SET status = 'Rejected' WHERE id = %s", (req_id,))
                    flash("This student already has an active mentor.", "warning")
                    return redirect(url_for("mentor_dashboard"))

            new_status = "Accepted" if action == "accept" else "Rejected"
            cur.execute("UPDATE mentor_requests SET status = %s WHERE id = %s", (new_status, req_id))
            if action == "accept":
                cur.execute(
                    "INSERT IGNORE INTO mentorship_connections (student_id, mentor_id, status) VALUES (%s, %s, 'Active')",
                    (req["student_id"], mid),
                )
            flash(f"Request {new_status.lower()}.", "success")
    finally:
        conn.close()
    return redirect(url_for("mentor_dashboard"))


@app.route("/mentor/assign-task", methods=["POST"])
@role_required("mentor")
def assign_task():
    mid = session["user_id"]
    student_id = request.form.get("student_id")
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    deadline = request.form.get("deadline") or None
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, %s, %s, %s, 'Pending')",
                (mid, student_id, title, description, deadline),
            )
            flash("Task assigned successfully!", "success")
    finally:
        conn.close()
    return redirect(url_for("mentor_dashboard"))


@app.route("/mentor/review-pow/<int:pow_id>", methods=["POST"])
@role_required("mentor")
def review_pow(pow_id):
    status = request.form.get("status", "Approved")
    feedback_text = request.form.get("feedback", "")
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE proof_of_work SET status = %s, mentor_feedback = %s, reviewed_at = %s WHERE id = %s",
                (status, feedback_text, datetime.now(), pow_id),
            )
            if status == "Approved":
                cur.execute("SELECT task_id FROM proof_of_work WHERE id = %s", (pow_id,))
                row = cur.fetchone()
                if row and row["task_id"]:
                    cur.execute("UPDATE tasks SET status = 'Completed' WHERE id = %s", (row["task_id"],))
            flash(f"Submission marked as {status}.", "success")
    finally:
        conn.close()
    return redirect(url_for("mentor_dashboard"))


# ==================== ALERT ROUTE (MENTOR & ADMIN) ====================
@app.route("/send-alert/<int:student_id>", methods=["POST"])
def send_alert(student_id):
    if "user_id" not in session or session.get("role") not in ("mentor", "admin"):
        abort(403)

    message = request.form.get("message", "").strip()
    if not message:
        message = "Reminder: You have been inactive for 7+ days. Please log in and complete your pending tasks."

    sender_id = session["user_id"]
    sender_role = session["role"]
    conn = get_db()
    try:
        with conn.cursor() as cur:
            ensure_notifications_table(cur)
            cur.execute(
                "INSERT INTO notifications (student_id, sender_id, sender_role, message) "
                "VALUES (%s, %s, %s, %s)",
                (student_id, sender_id, sender_role, message),
            )
            flash("Alert notification sent to student!", "success")
    finally:
        conn.close()

    if sender_role == "mentor":
        return redirect(url_for("mentor_dashboard"))
    return redirect(url_for("admin_dashboard"))


# ==================== ADMIN ROUTES ====================
@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT u.id, u.full_name, u.email, u.role, u.is_active, u.streak_days, u.created_at, "
                "(SELECT COUNT(*) FROM mentorship_connections mc WHERE mc.mentor_id = u.id AND mc.status = 'Active') AS mentee_count "
                "FROM users u ORDER BY u.created_at DESC"
            )
            users = cur.fetchall()
            cur.execute(
                "SELECT u.full_name, u.email, COALESCE(sp.progress_percent, 0) AS progress_percent, u.streak_days "
                "FROM users u LEFT JOIN student_profiles sp ON u.id = sp.user_id "
                "WHERE u.role = 'student' ORDER BY progress_percent DESC LIMIT 5"
            )
            top_performers = cur.fetchall()

            now = datetime.now()
            inactive_students = []
            cur.execute(
                "SELECT u.id, u.full_name, u.email, u.streak_days, u.last_login, "
                "COALESCE(sp.progress_percent, 0) AS progress_percent "
                "FROM users u LEFT JOIN student_profiles sp ON u.id = sp.user_id "
                "WHERE u.role = 'student'"
            )
            for s in cur.fetchall():
                last_login = s.get("last_login")
                days_inactive = (now - last_login).days if last_login else 99
                if days_inactive >= 7 or (s.get("streak_days") or 0) == 0:
                    s["days_inactive"] = days_inactive
                    inactive_students.append(s)

            total_students = sum(1 for u in users if u["role"] == "student")
            total_mentors = sum(1 for u in users if u["role"] == "mentor")
            cur.execute("SELECT COUNT(*) AS cnt FROM mentorship_connections WHERE status='Active'")
            active_connections = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM proof_of_work")
            total_pow = cur.fetchone()["cnt"]

            return render_template(
                "admin_dashboard.html",
                users=users,
                top_performers=top_performers,
                inactive_students=inactive_students,
                total_students=total_students,
                total_mentors=total_mentors,
                active_connections=active_connections,
                total_pow=total_pow,
                max_mentees=MAX_MENTEES,
            )
    finally:
        conn.close()


@app.route("/admin/add-user", methods=["POST"])
@role_required("admin")
def admin_add_user():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "student")
    interests = request.form.get("interests", "").strip()
    career_goal = request.form.get("career_goal", "").strip()

    if role not in ("student", "mentor"):
        role = "student"

    if not full_name or not email or len(password) < 6:
        flash("Please fill all required fields (password min 6 characters).", "danger")
        return redirect(url_for("admin_dashboard"))

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                flash("An account with that email already exists.", "warning")
                return redirect(url_for("admin_dashboard"))

            pw_hash = generate_password_hash(password)
            cur.execute(
                "INSERT INTO users (full_name, email, password_hash, role, is_active, streak_days) "
                "VALUES (%s, %s, %s, %s, TRUE, 1)",
                (full_name, email, pw_hash, role),
            )
            uid = cur.lastrowid

            if role == "student":
                cur.execute(
                    "INSERT INTO student_profiles (user_id, interests, learning_level, career_goal, progress_percent) "
                    "VALUES (%s, %s, 'Beginner', %s, 0)",
                    (uid, interests, career_goal),
                )
            else:
                cur.execute(
                    "INSERT INTO mentor_profiles (user_id, expertise_areas, interests, career_focus, years_experience) "
                    "VALUES (%s, %s, %s, %s, 2)",
                    (uid, interests, interests, career_goal),
                )

            flash(f"{role.capitalize()} account for {full_name} created successfully!", "success")
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/toggle-user/<int:user_id>", methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET is_active = NOT is_active WHERE id = %s AND role != 'admin'",
                (user_id,),
            )
            flash("User status updated.", "success")
    finally:
        conn.close()
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
