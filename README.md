# HostelCare – Hostel Maintenance and Room Issue Tracker

A web application that replaces the paper complaint register in a college hostel.
Students raise maintenance and room complaints online, the warden assigns them to
maintenance staff, staff update progress, and every complaint is tracked from
**Open → Assigned → In Progress → Resolved → Closed** with a full timeline.

**Tech stack:** Python 3 · Flask · SQLite · HTML/CSS (Jinja2 templates) · Vanilla JS

---

## 1. How to run

```bash
pip install -r requirements.txt
python init_db.py        # creates hostel.db with demo rooms, users and complaints
python app.py            # open http://127.0.0.1:5000
```

| Role    | Email                   | Password   |
|---------|-------------------------|------------|
| Warden  | warden@hostel.com       | admin123   |
| Staff   | electrician@hostel.com  | staff123   |
| Student | student@hostel.com      | student123 |

(Other staff: plumber@, carpenter@, cleaning@, it@hostel.com — all `staff123`.)

---

## 2. Abstract

Hostel maintenance complaints are usually reported verbally or in a register, so
they get lost, are not prioritised, and nobody knows their status. HostelCare is a
role-based web system where students log issues with category, priority and an
optional photo; the warden assigns them to the right technician; staff update
progress; and students confirm the fix with a rating. SLA-based overdue alerts,
room allocation, a notice board and CSV reports help the hostel administration
monitor maintenance efficiently and transparently.

## 3. Modules

| Module | User | Functions |
|---|---|---|
| Authentication | All | Login, student self-registration, logout, profile & password change, role-based access control |
| Complaint Management | Student | Raise complaint (room / common area, category, priority, photo), view status & timeline, withdraw open complaint, close with rating or reopen |
| Task Management | Staff | View assigned tasks sorted by priority, mark In Progress / Resolved with remarks |
| Complaint Administration | Warden | View/search/filter all complaints, assign staff (specialization match shown), change priority/status, add remarks, reject |
| Room Management | Warden | Add/delete rooms, allot & vacate students, capacity check, mark room Under Maintenance, room-wise complaint history |
| User Management | Warden | Add staff / wardens / students, activate / deactivate accounts |
| Notice Board | Warden / All | Publish and delete notices; everyone can view |
| Dashboard & Reports | Warden | Status counts, overdue list, category chart, staff workload & rating, avg. resolution time, bed occupancy, CSV export |

### SLA (response-time targets)
| Priority | Must be resolved within |
|---|---|
| Urgent | 6 hours |
| High | 24 hours |
| Medium | 48 hours |
| Low | 72 hours |

Pending complaints past their target are highlighted as **Overdue**.

## 4. Complaint life cycle

```
           withdraw (student)
   Open ─────────────────────► (deleted)
    │ assign (warden)
    ▼
 Assigned ──► In Progress ──► Resolved ──► Closed (student rates 1–5)
    ▲            (staff)        (staff)  │
    └──────────── reopen (student) ──────┘
 Any stage ──► Rejected (warden, with reason)
```

## 5. Database design

```
 rooms                    users                      complaints
 ───────────             ─────────────              ─────────────────
 id (PK)       1 ──── N  id (PK)          1 ──── N   id (PK)
 room_no (UQ)            name                        ticket_no (UQ)
 block                   email (UQ)                  student_id (FK users)
 floor                   password_hash               room_id (FK rooms)
 capacity                role                        category, title,
 room_type               phone, reg_no               description, priority
 status                  specialization              status
                         room_id (FK rooms)          assigned_to (FK users)
                         is_active                   image, rating, feedback
                                                     created_at, updated_at,
 notices                                             resolved_at
 ───────────                                              │ 1
 id (PK)                 complaint_updates                │
 title, body             ──────────────────               │ N
 created_by (FK users)   id (PK), complaint_id (FK) ◄─────┘
 created_at              user_id (FK), status, remark, created_at
```

* `users.role` ∈ {student, staff, admin}
* `complaints.status` ∈ {Open, Assigned, In Progress, Resolved, Closed, Rejected}
* `complaint_updates` stores every status change → audit trail / timeline.

## 6. Data flow (Level 0)

```
            complaint, rating                    assignment, notices
 ┌─────────┐ ─────────────────►┌──────────────┐◄──────────────── ┌────────┐
 │ Student │                   │  HostelCare  │                  │ Warden │
 └─────────┘ ◄─────────────────│    System    │────────────────► └────────┘
            status, notices    └──────────────┘  reports, alerts
                                  ▲        │
                   progress update│        │assigned tasks
                                  │        ▼
                                ┌────────────┐
                                │   Staff    │
                                └────────────┘
```

## 7. Project structure

```
hostel_tracker/
├── app.py              # Flask app: routes, auth, business logic
├── schema.sql          # Database schema
├── init_db.py          # Creates DB + demo data
├── requirements.txt
├── static/
│   ├── style.css       # UI styling (responsive)
│   ├── app.js          # image preview, form helpers
│   └── uploads/        # complaint photos
└── templates/          # Jinja2 pages
    ├── base.html, _macros.html, login.html, register.html, profile.html
    ├── student_dashboard.html, new_complaint.html, complaint_detail.html
    ├── staff_dashboard.html
    ├── admin_dashboard.html, admin_complaints.html, admin_rooms.html,
    │   room_detail.html, admin_users.html
    ├── notices.html, error.html
```

## 8. Security features
* Passwords hashed (Werkzeug PBKDF2), never stored in plain text
* Role-based route protection; students see only their own complaints, staff only theirs
* Parameterised SQL queries (prevents SQL injection)
* Upload whitelist (images only), secure filenames, 4 MB limit
* Jinja2 auto-escaping (prevents XSS)

## 9. Future enhancements
* Email / SMS / WhatsApp notification on status change
* Mobile app or PWA, QR code on each room door to raise a complaint
* Mess menu & feedback module, leave / outpass requests
* Auto-assignment of staff by specialization and workload
* Monthly PDF reports and charts
