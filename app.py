"""
Hostel Maintenance and Room Issue Tracker
-----------------------------------------
A Flask + SQLite web application where
  * Students raise maintenance / room complaints and track them,
  * the Warden (admin) assigns them to maintenance staff, manages rooms,
    users and notices, and views reports,
  * Maintenance staff update the progress of the work assigned to them.

Run:
    pip install -r requirements.txt
    python init_db.py      # creates hostel.db with demo data
    python app.py          # open http://127.0.0.1:5000
"""

import csv
import io
import os
import sqlite3
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "hostel.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}

CATEGORIES = ["Electrical", "Plumbing", "Carpentry", "Cleaning", "Internet / Wi-Fi",
              "Furniture", "Pest Control", "Water Supply", "Other"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]
STATUSES = ["Open", "Assigned", "In Progress", "Resolved", "Closed", "Rejected"]
STAFF_STATUSES = ["In Progress", "Resolved"]
# Hours after which an unresolved complaint is flagged as overdue (SLA)
SLA_HOURS = {"Urgent": 6, "High": 24, "Medium": 48, "Low": 72}

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key"),
    UPLOAD_FOLDER=UPLOAD_FOLDER,
    MAX_CONTENT_LENGTH=4 * 1024 * 1024,  # 4 MB image limit
)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# --------------------------------------------------------------------------- #
# Database helpers
# --------------------------------------------------------------------------- #
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_ticket_no():
    return "HT" + datetime.now().strftime("%y%m%d") + "-" + uuid.uuid4().hex[:4].upper()


def add_update(complaint_id, status, remark):
    execute("INSERT INTO complaint_updates (complaint_id, user_id, status, remark, created_at) "
            "VALUES (?,?,?,?,?)", (complaint_id, session.get("user_id"), status, remark, now()))


def is_overdue(c):
    """True if the complaint is still pending past its priority SLA."""
    if c["status"] in ("Resolved", "Closed", "Rejected"):
        return False
    created = datetime.strptime(c["created_at"], "%Y-%m-%d %H:%M:%S")
    return datetime.now() - created > timedelta(hours=SLA_HOURS.get(c["priority"], 48))


# Feather-style SVG icon paths used by the icon() macro in templates/_macros.html
ICONS = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    "list": '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><circle cx="3.5" cy="6" r=".5"/><circle cx="3.5" cy="12" r=".5"/><circle cx="3.5" cy="18" r=".5"/>',
    "plus": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/>',
    "tool": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    "home": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    "user": '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>',
    "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
    "menu": '<line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
    "alert": '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "inbox": '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "bed": '<path d="M2 4v16"/><path d="M2 8h18a2 2 0 0 1 2 2v10"/><path d="M2 17h20"/><path d="M6 8v9"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "camera": '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
}
app.jinja_env.globals.update(is_overdue=is_overdue, STATUSES=STATUSES,
                             CATEGORIES=CATEGORIES, PRIORITIES=PRIORITIES, ICONS=ICONS)


# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
@app.before_request
def load_user():
    g.user = None
    if "user_id" in session:
        g.user = query("SELECT * FROM users WHERE id=? AND is_active=1",
                       (session["user_id"],), one=True)
        if g.user is None:
            session.clear()


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login", next=request.path))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def home_for(role):
    return {"admin": "admin_dashboard", "staff": "staff_dashboard"}.get(role, "student_dashboard")


@app.route("/")
def index():
    if g.user:
        return redirect(url_for(home_for(g.user["role"])))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        user = query("SELECT * FROM users WHERE email=?", (email,), one=True)
        if user and user["is_active"] and check_password_hash(user["password_hash"], request.form["password"]):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome, {user['name']}!", "success")
            nxt = request.args.get("next")
            if nxt and nxt.startswith("/"):
                return redirect(nxt)
            return redirect(url_for(home_for(user["role"])))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Self-registration is only for students; staff are added by the warden."""
    if request.method == "POST":
        f = request.form
        email = f["email"].strip().lower()
        if f["password"] != f["confirm"]:
            flash("Passwords do not match.", "danger")
        elif len(f["password"]) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif query("SELECT id FROM users WHERE email=?", (email,), one=True):
            flash("An account with this email already exists.", "danger")
        else:
            execute("INSERT INTO users (name,email,password_hash,role,phone,reg_no,created_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (f["name"].strip(), email, generate_password_hash(f["password"]),
                     "student", f.get("phone"), f.get("reg_no"), now()))
            flash("Registration successful. Please log in. The warden will allot your room.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
@login_required()
def profile():
    if request.method == "POST":
        f = request.form
        if f.get("new_password"):
            if not check_password_hash(g.user["password_hash"], f.get("old_password", "")):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("profile"))
            if len(f["new_password"]) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return redirect(url_for("profile"))
            execute("UPDATE users SET password_hash=? WHERE id=?",
                    (generate_password_hash(f["new_password"]), g.user["id"]))
        execute("UPDATE users SET name=?, phone=? WHERE id=?",
                (f["name"].strip(), f.get("phone"), g.user["id"]))
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    room = query("SELECT * FROM rooms WHERE id=?", (g.user["room_id"],), one=True) if g.user["room_id"] else None
    return render_template("profile.html", room=room)


# --------------------------------------------------------------------------- #
# Common complaint query
# --------------------------------------------------------------------------- #
COMPLAINT_SELECT = """
SELECT c.*, s.name AS student_name, s.reg_no, r.room_no, r.block,
       st.name AS staff_name
FROM complaints c
JOIN users s       ON s.id = c.student_id
LEFT JOIN rooms r  ON r.id = c.room_id
LEFT JOIN users st ON st.id = c.assigned_to
"""


def get_complaint_or_404(cid):
    c = query(COMPLAINT_SELECT + " WHERE c.id=?", (cid,), one=True)
    if c is None:
        abort(404)
    role = g.user["role"]
    if role == "student" and c["student_id"] != g.user["id"]:
        abort(403)
    if role == "staff" and c["assigned_to"] != g.user["id"]:
        abort(403)
    return c


def status_counts(where="", args=()):
    rows = query(f"SELECT status, COUNT(*) n FROM complaints {where} GROUP BY status", args)
    counts = {s: 0 for s in STATUSES}
    for r in rows:
        counts[r["status"]] = r["n"]
    counts["Total"] = sum(counts.values())
    counts["Pending"] = counts["Open"] + counts["Assigned"] + counts["In Progress"]
    return counts


# --------------------------------------------------------------------------- #
# Student module
# --------------------------------------------------------------------------- #
@app.route("/student")
@login_required("student")
def student_dashboard():
    complaints = query(COMPLAINT_SELECT + " WHERE c.student_id=? ORDER BY c.created_at DESC",
                       (g.user["id"],))
    room = query("SELECT * FROM rooms WHERE id=?", (g.user["room_id"],), one=True) if g.user["room_id"] else None
    roommates = query("SELECT name, reg_no FROM users WHERE room_id=? AND id<>? AND role='student'",
                      (g.user["room_id"], g.user["id"])) if room else []
    notices = query("SELECT * FROM notices ORDER BY created_at DESC LIMIT 3")
    return render_template("student_dashboard.html", complaints=complaints, room=room,
                           roommates=roommates, notices=notices,
                           counts=status_counts("WHERE student_id=?", (g.user["id"],)))


def allowed_file(name):
    return "." in name and name.rsplit(".", 1)[1].lower() in ALLOWED_EXT


@app.route("/complaints/new", methods=["GET", "POST"])
@login_required("student")
def new_complaint():
    if request.method == "POST":
        f = request.form
        if f["category"] not in CATEGORIES or f["priority"] not in PRIORITIES:
            abort(400)
        image_name = None
        file = request.files.get("image")
        if file and file.filename:
            if not allowed_file(file.filename):
                flash("Only image files (png, jpg, jpeg, gif, webp) are allowed.", "danger")
                return redirect(url_for("new_complaint"))
            image_name = uuid.uuid4().hex[:10] + "_" + secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], image_name))

        # Room defaults to the student's allotted room; common-area issues have none
        room_id = g.user["room_id"] if f.get("location") != "common" else None
        title = f["title"].strip()
        if f.get("location") == "common" and f.get("common_area"):
            title = f"[{f['common_area'].strip()}] {title}"

        ticket = new_ticket_no()
        cid = execute("INSERT INTO complaints (ticket_no,student_id,room_id,category,title,description,"
                      "priority,image,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (ticket, g.user["id"], room_id, f["category"], title,
                       f["description"].strip(), f["priority"], image_name, now(), now()))
        add_update(cid, "Open", "Complaint registered by student.")
        flash(f"Complaint registered. Your ticket number is {ticket}.", "success")
        return redirect(url_for("complaint_detail", cid=cid))
    return render_template("new_complaint.html")


@app.route("/complaints/<int:cid>")
@login_required()
def complaint_detail(cid):
    c = get_complaint_or_404(cid)
    updates = query("SELECT u.*, us.name, us.role FROM complaint_updates u "
                    "LEFT JOIN users us ON us.id=u.user_id WHERE complaint_id=? ORDER BY u.id", (cid,))
    staff = query("SELECT id, name, specialization FROM users WHERE role='staff' AND is_active=1 ORDER BY name") \
        if g.user["role"] == "admin" else []
    return render_template("complaint_detail.html", c=c, updates=updates, staff=staff)


@app.route("/complaints/<int:cid>/feedback", methods=["POST"])
@login_required("student")
def complaint_feedback(cid):
    """Student confirms the fix (closes ticket with rating) or reopens it."""
    c = get_complaint_or_404(cid)
    if c["status"] != "Resolved":
        flash("Feedback can be given only after the issue is resolved.", "warning")
        return redirect(url_for("complaint_detail", cid=cid))
    if request.form.get("action") == "reopen":
        execute("UPDATE complaints SET status='Open', assigned_to=NULL, resolved_at=NULL, updated_at=? WHERE id=?",
                (now(), cid))
        add_update(cid, "Open", "Reopened by student: " + request.form.get("feedback", "").strip())
        flash("Complaint reopened.", "info")
    else:
        rating = int(request.form.get("rating", 5))
        rating = min(max(rating, 1), 5)
        execute("UPDATE complaints SET status='Closed', rating=?, feedback=?, updated_at=? WHERE id=?",
                (rating, request.form.get("feedback", "").strip(), now(), cid))
        add_update(cid, "Closed", f"Closed by student with rating {rating}/5.")
        flash("Thank you for your feedback!", "success")
    return redirect(url_for("complaint_detail", cid=cid))


@app.route("/complaints/<int:cid>/withdraw", methods=["POST"])
@login_required("student")
def withdraw_complaint(cid):
    c = get_complaint_or_404(cid)
    if c["status"] != "Open":
        flash("Only complaints that are still Open can be withdrawn.", "warning")
    else:
        execute("DELETE FROM complaints WHERE id=?", (cid,))
        flash("Complaint withdrawn.", "info")
        return redirect(url_for("student_dashboard"))
    return redirect(url_for("complaint_detail", cid=cid))


# --------------------------------------------------------------------------- #
# Staff module
# --------------------------------------------------------------------------- #
@app.route("/staff")
@login_required("staff")
def staff_dashboard():
    show = request.args.get("show", "active")
    cond = "AND c.status IN ('Assigned','In Progress')" if show == "active" else ""
    tasks = query(COMPLAINT_SELECT + f" WHERE c.assigned_to=? {cond} "
                  "ORDER BY CASE c.priority WHEN 'Urgent' THEN 0 WHEN 'High' THEN 1 "
                  "WHEN 'Medium' THEN 2 ELSE 3 END, c.created_at", (g.user["id"],))
    return render_template("staff_dashboard.html", tasks=tasks, show=show,
                           counts=status_counts("WHERE assigned_to=?", (g.user["id"],)))


@app.route("/complaints/<int:cid>/progress", methods=["POST"])
@login_required("staff")
def staff_update(cid):
    c = get_complaint_or_404(cid)
    status = request.form["status"]
    if status not in STAFF_STATUSES or c["status"] in ("Closed", "Rejected"):
        abort(400)
    remark = request.form.get("remark", "").strip() or f"Marked {status} by staff."
    resolved_at = now() if status == "Resolved" else None
    execute("UPDATE complaints SET status=?, updated_at=?, resolved_at=? WHERE id=?",
            (status, now(), resolved_at, cid))
    add_update(cid, status, remark)
    flash(f"Ticket {c['ticket_no']} updated to {status}.", "success")
    return redirect(url_for("complaint_detail", cid=cid))


# --------------------------------------------------------------------------- #
# Admin (Warden) module
# --------------------------------------------------------------------------- #
@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    counts = status_counts()
    by_category = query("SELECT category, COUNT(*) n FROM complaints GROUP BY category ORDER BY n DESC")
    by_block = query("SELECT COALESCE(r.block,'Common Area') block, COUNT(*) n FROM complaints c "
                     "LEFT JOIN rooms r ON r.id=c.room_id GROUP BY block ORDER BY n DESC")
    pending = query(COMPLAINT_SELECT + " WHERE c.status IN ('Open','Assigned','In Progress') "
                    "ORDER BY c.created_at")
    overdue = [c for c in pending if is_overdue(c)]
    recent = query(COMPLAINT_SELECT + " ORDER BY c.created_at DESC LIMIT 6")
    staff_load = query("SELECT u.name, u.specialization, "
                       "SUM(CASE WHEN c.status IN ('Assigned','In Progress') THEN 1 ELSE 0 END) active, "
                       "SUM(CASE WHEN c.status IN ('Resolved','Closed') THEN 1 ELSE 0 END) done, "
                       "ROUND(AVG(c.rating),1) avg_rating "
                       "FROM users u LEFT JOIN complaints c ON c.assigned_to=u.id "
                       "WHERE u.role='staff' GROUP BY u.id ORDER BY active DESC")
    avg_res = query("SELECT ROUND(AVG((julianday(resolved_at)-julianday(created_at))*24),1) h "
                    "FROM complaints WHERE resolved_at IS NOT NULL", one=True)["h"]
    avg_rating = query("SELECT ROUND(AVG(rating),1) r FROM complaints WHERE rating IS NOT NULL", one=True)["r"]
    rooms = query("SELECT COUNT(*) total, SUM(CASE WHEN status='Under Maintenance' THEN 1 ELSE 0 END) maint, "
                  "SUM(capacity) beds FROM rooms", one=True)
    occupied = query("SELECT COUNT(*) n FROM users WHERE role='student' AND room_id IS NOT NULL", one=True)["n"]
    max_cat = max([r["n"] for r in by_category], default=1)
    return render_template("admin_dashboard.html", counts=counts, by_category=by_category,
                           by_block=by_block, overdue=overdue, recent=recent, staff_load=staff_load,
                           avg_res=avg_res, avg_rating=avg_rating, rooms=rooms,
                           occupied=occupied, max_cat=max_cat)


def filtered_complaints(args):
    sql, params = COMPLAINT_SELECT + " WHERE 1=1", []
    for field, col in (("status", "c.status"), ("category", "c.category"),
                       ("priority", "c.priority"), ("block", "r.block")):
        if args.get(field):
            sql += f" AND {col}=?"
            params.append(args[field])
    if args.get("q"):
        sql += " AND (c.ticket_no LIKE ? OR c.title LIKE ? OR s.name LIKE ? OR r.room_no LIKE ?)"
        params += [f"%{args['q']}%"] * 4
    sql += " ORDER BY c.created_at DESC"
    rows = query(sql, params)
    if args.get("overdue"):
        rows = [c for c in rows if is_overdue(c)]
    return rows


@app.route("/admin/complaints")
@login_required("admin")
def admin_complaints():
    complaints = filtered_complaints(request.args)
    blocks = [r["block"] for r in query("SELECT DISTINCT block FROM rooms ORDER BY block")]
    return render_template("admin_complaints.html", complaints=complaints, blocks=blocks)


@app.route("/admin/complaints/export")
@login_required("admin")
def export_complaints():
    rows = filtered_complaints(request.args)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Ticket", "Title", "Category", "Priority", "Status", "Student", "Reg No",
                "Room", "Block", "Assigned To", "Created", "Resolved", "Rating", "Feedback"])
    for c in rows:
        w.writerow([c["ticket_no"], c["title"], c["category"], c["priority"], c["status"],
                    c["student_name"], c["reg_no"], c["room_no"] or "Common", c["block"] or "-",
                    c["staff_name"] or "-", c["created_at"], c["resolved_at"] or "-",
                    c["rating"] or "-", c["feedback"] or ""])
    fname = f"complaints_report_{datetime.now():%Y%m%d}.csv"
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={fname}"})


@app.route("/admin/complaints/<int:cid>/manage", methods=["POST"])
@login_required("admin")
def admin_manage(cid):
    c = get_complaint_or_404(cid)
    f = request.form
    action = f.get("action")
    remark = f.get("remark", "").strip()
    if action == "assign":
        staff = query("SELECT * FROM users WHERE id=? AND role='staff'", (f.get("staff_id"),), one=True)
        if not staff:
            flash("Select a valid staff member.", "danger")
            return redirect(url_for("complaint_detail", cid=cid))
        priority = f.get("priority") if f.get("priority") in PRIORITIES else c["priority"]
        execute("UPDATE complaints SET assigned_to=?, status='Assigned', priority=?, updated_at=? WHERE id=?",
                (staff["id"], priority, now(), cid))
        add_update(cid, "Assigned", remark or f"Assigned to {staff['name']} ({staff['specialization']}).")
        flash(f"Assigned to {staff['name']}.", "success")
    elif action == "status":
        status = f.get("status")
        if status not in STATUSES:
            abort(400)
        resolved_at = now() if status == "Resolved" else (c["resolved_at"] if status == "Closed" else None)
        execute("UPDATE complaints SET status=?, updated_at=?, resolved_at=? WHERE id=?",
                (status, now(), resolved_at, cid))
        add_update(cid, status, remark or f"Status changed to {status} by warden.")
        flash(f"Status changed to {status}.", "success")
    elif action == "remark" and remark:
        add_update(cid, c["status"], remark)
        flash("Remark added.", "success")
    return redirect(url_for("complaint_detail", cid=cid))


# ---- Rooms -------------------------------------------------------------- #
@app.route("/admin/rooms", methods=["GET", "POST"])
@login_required("admin")
def admin_rooms():
    if request.method == "POST":
        f = request.form
        try:
            execute("INSERT INTO rooms (room_no,block,floor,capacity,room_type) VALUES (?,?,?,?,?)",
                    (f["room_no"].strip().upper(), f["block"].strip(), int(f["floor"]),
                     int(f["capacity"]), f["room_type"]))
            flash("Room added.", "success")
        except sqlite3.IntegrityError:
            flash("A room with that number already exists.", "danger")
        return redirect(url_for("admin_rooms"))
    rooms = query("SELECT r.*, COUNT(u.id) occupants, "
                  "(SELECT COUNT(*) FROM complaints c WHERE c.room_id=r.id "
                  " AND c.status IN ('Open','Assigned','In Progress')) open_issues "
                  "FROM rooms r LEFT JOIN users u ON u.room_id=r.id AND u.role='student' "
                  "GROUP BY r.id ORDER BY r.block, r.room_no")
    unallotted = query("SELECT id, name, reg_no FROM users WHERE role='student' AND room_id IS NULL "
                       "AND is_active=1 ORDER BY name")
    return render_template("admin_rooms.html", rooms=rooms, unallotted=unallotted)


@app.route("/admin/rooms/<int:rid>")
@login_required("admin")
def room_detail(rid):
    room = query("SELECT * FROM rooms WHERE id=?", (rid,), one=True) or abort(404)
    occupants = query("SELECT * FROM users WHERE room_id=? AND role='student'", (rid,))
    history = query(COMPLAINT_SELECT + " WHERE c.room_id=? ORDER BY c.created_at DESC", (rid,))
    unallotted = query("SELECT id, name, reg_no FROM users WHERE role='student' AND room_id IS NULL "
                       "AND is_active=1 ORDER BY name")
    return render_template("room_detail.html", room=room, occupants=occupants,
                           history=history, unallotted=unallotted)


@app.route("/admin/rooms/<int:rid>/allot", methods=["POST"])
@login_required("admin")
def allot_room(rid):
    room = query("SELECT * FROM rooms WHERE id=?", (rid,), one=True) or abort(404)
    count = query("SELECT COUNT(*) n FROM users WHERE room_id=? AND role='student'", (rid,), one=True)["n"]
    if count >= room["capacity"]:
        flash(f"Room {room['room_no']} is already full.", "danger")
    else:
        execute("UPDATE users SET room_id=? WHERE id=? AND role='student'", (rid, request.form["student_id"]))
        flash(f"Student allotted to room {room['room_no']}.", "success")
    return redirect(request.referrer or url_for("admin_rooms"))


@app.route("/admin/students/<int:uid>/vacate", methods=["POST"])
@login_required("admin")
def vacate_room(uid):
    execute("UPDATE users SET room_id=NULL WHERE id=? AND role='student'", (uid,))
    flash("Student vacated from room.", "info")
    return redirect(request.referrer or url_for("admin_rooms"))


@app.route("/admin/rooms/<int:rid>/status", methods=["POST"])
@login_required("admin")
def room_status(rid):
    status = request.form["status"]
    if status in ("Available", "Under Maintenance"):
        execute("UPDATE rooms SET status=? WHERE id=?", (status, rid))
        flash("Room status updated.", "success")
    return redirect(request.referrer or url_for("admin_rooms"))


@app.route("/admin/rooms/<int:rid>/delete", methods=["POST"])
@login_required("admin")
def delete_room(rid):
    if query("SELECT 1 FROM users WHERE room_id=?", (rid,), one=True):
        flash("Vacate all occupants before deleting the room.", "danger")
    else:
        execute("DELETE FROM rooms WHERE id=?", (rid,))
        flash("Room deleted.", "info")
    return redirect(url_for("admin_rooms"))


# ---- Users -------------------------------------------------------------- #
@app.route("/admin/users", methods=["GET", "POST"])
@login_required("admin")
def admin_users():
    if request.method == "POST":
        f = request.form
        email = f["email"].strip().lower()
        if query("SELECT id FROM users WHERE email=?", (email,), one=True):
            flash("Email already in use.", "danger")
        else:
            role = f["role"] if f["role"] in ("staff", "admin", "student") else "staff"
            execute("INSERT INTO users (name,email,password_hash,role,phone,specialization,reg_no,created_at) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (f["name"].strip(), email, generate_password_hash(f["password"]), role,
                     f.get("phone"), f.get("specialization") if role == "staff" else None,
                     f.get("reg_no") if role == "student" else None, now()))
            flash(f"{role.title()} account created.", "success")
        return redirect(url_for("admin_users"))
    role = request.args.get("role", "")
    sql = ("SELECT u.*, r.room_no FROM users u LEFT JOIN rooms r ON r.id=u.room_id "
           + ("WHERE u.role=? " if role else "") + "ORDER BY u.role, u.name")
    users = query(sql, (role,) if role else ())
    return render_template("admin_users.html", users=users, role=role)


@app.route("/admin/users/<int:uid>/toggle", methods=["POST"])
@login_required("admin")
def toggle_user(uid):
    if uid == g.user["id"]:
        flash("You cannot deactivate your own account.", "danger")
    else:
        execute("UPDATE users SET is_active = 1 - is_active WHERE id=?", (uid,))
        flash("User status changed.", "info")
    return redirect(url_for("admin_users"))


# ---- Notices ------------------------------------------------------------ #
@app.route("/notices", methods=["GET", "POST"])
@login_required()
def notices():
    if request.method == "POST":
        if g.user["role"] != "admin":
            abort(403)
        execute("INSERT INTO notices (title, body, created_by, created_at) VALUES (?,?,?,?)",
                (request.form["title"].strip(), request.form["body"].strip(), g.user["id"], now()))
        flash("Notice published.", "success")
        return redirect(url_for("notices"))
    items = query("SELECT n.*, u.name FROM notices n LEFT JOIN users u ON u.id=n.created_by "
                  "ORDER BY n.created_at DESC")
    return render_template("notices.html", notices=items)


@app.route("/notices/<int:nid>/delete", methods=["POST"])
@login_required("admin")
def delete_notice(nid):
    execute("DELETE FROM notices WHERE id=?", (nid,))
    flash("Notice deleted.", "info")
    return redirect(url_for("notices"))


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, msg="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, msg="The page you are looking for does not exist."), 404


@app.errorhandler(413)
def too_large(_e):
    flash("Image too large (max 4 MB).", "danger")
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    if not os.path.exists(DATABASE):
        print("Database not found. Run:  python init_db.py")
    app.run(debug=True)
