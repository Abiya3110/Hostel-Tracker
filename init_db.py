"""Create hostel.db from schema.sql and load demo data.

Usage:  python init_db.py          (asks before overwriting)
        python init_db.py --force
"""
import os
import random
import sqlite3
import sys
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "hostel.db")


def ts(hours_ago):
    return (datetime.now() - timedelta(hours=hours_ago)).strftime("%Y-%m-%d %H:%M:%S")


def main():
    if os.path.exists(DB) and "--force" not in sys.argv:
        if input("hostel.db exists. Overwrite? (y/N): ").lower() != "y":
            return
    con = sqlite3.connect(DB)
    with open(os.path.join(BASE, "schema.sql")) as f:
        con.executescript(f.read())
    cur = con.cursor()

    # Rooms: Block A (boys) and Block B (girls), 2 floors, 4 rooms each
    for block in ("A", "B"):
        for floor in (1, 2):
            for n in range(1, 5):
                cur.execute("INSERT INTO rooms (room_no,block,floor,capacity,room_type) VALUES (?,?,?,?,?)",
                            (f"{block}{floor}0{n}", f"Block {block}", floor, 2 if n < 4 else 3,
                             "AC" if n == 1 else "Non-AC"))

    pw = generate_password_hash
    users = [
        ("Warden", "warden@hostel.com", pw("admin123"), "admin", "9876500000", None, None, None),
        ("Rajesh Kumar", "electrician@hostel.com", pw("staff123"), "staff", "9876500001", None, "Electrical", None),
        ("Binu Babu", "plumber@hostel.com", pw("staff123"), "staff", "9876500002", None, "Plumbing", None),
        ("Mohan Das", "carpenter@hostel.com", pw("staff123"), "staff", "9876500003", None, "Carpentry", None),
        ("Lissy Thomas", "cleaning@hostel.com", pw("staff123"), "staff", "9876500004", None, "Cleaning", None),
        ("Arjun Nair", "it@hostel.com", pw("staff123"), "staff", "9876500005", None, "Internet / Wi-Fi", None),
        ("Anjali Menon", "student@hostel.com", pw("student123"), "student", "9000000001", "VJC23CS001", None, 9),
        ("Fathima Rasheed", "fathima@hostel.com", pw("student123"), "student", "9000000002", "VJC23CS014", None, 9),
        ("Rahul Krishnan", "rahul@hostel.com", pw("student123"), "student", "9000000003", "VJC23CS027", None, 1),
        ("Aswin Joseph", "aswin@hostel.com", pw("student123"), "student", "9000000004", "VJC23EC008", None, 2),
        ("Sneha Varghese", "sneha@hostel.com", pw("student123"), "student", "9000000005", "VJC23ME019", None, 10),
        ("Nikhil Raj", "nikhil@hostel.com", pw("student123"), "student", "9000000006", "VJC23CS041", None, None),
    ]
    cur.executemany("INSERT INTO users (name,email,password_hash,role,phone,reg_no,specialization,room_id) "
                    "VALUES (?,?,?,?,?,?,?,?)", users)

    # (student_id, room_id, category, title, desc, priority, status, staff_id, hours_ago, rating)
    demo = [
        (7, 9, "Electrical", "Ceiling fan not working", "Fan stopped completely since last night.", "High", "Closed", 2, 120, 5),
        (7, 9, "Plumbing", "Tap leaking in bathroom", "Continuous dripping from the wash-basin tap.", "Medium", "In Progress", 3, 30, None),
        (8, 9, "Internet / Wi-Fi", "Wi-Fi very slow on 2nd floor", "Speed below 1 Mbps in the evening.", "Medium", "Assigned", 6, 20, None),
        (9, 1, "Carpentry", "Cupboard door hinge broken", "Left door of the cupboard has come off.", "Low", "Open", None, 5, None),
        (10, 2, "Electrical", "Tube light flickering", "Tube light near study table keeps flickering.", "Medium", "Resolved", 2, 50, None),
        (11, 10, "Pest Control", "Cockroaches in room", "Lots of cockroaches near the window area.", "High", "Open", None, 60, None),
        (9, None, "Water Supply", "[Block A 1st floor washroom] No water supply", "No water since morning in the common washroom.", "Urgent", "Assigned", 3, 3, None),
        (11, 10, "Cleaning", "Room not cleaned", "Room was skipped during weekly cleaning.", "Low", "Closed", 5, 200, 4),
        (8, 9, "Furniture", "Chair broken", "Study chair leg is cracked.", "Low", "Rejected", None, 150, None),
    ]
    for i, (sid, rid, cat, title, desc, pri, status, staff, h, rating) in enumerate(demo, 1):
        created = ts(h)
        resolved = ts(h - 10) if status in ("Resolved", "Closed") else None
        cur.execute("INSERT INTO complaints (ticket_no,student_id,room_id,category,title,description,priority,"
                    "status,assigned_to,rating,created_at,updated_at,resolved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"HT{datetime.now():%y%m%d}-D{i:03d}", sid, rid, cat, title, desc, pri, status, staff,
                     rating, created, resolved or created, resolved))
        cid = cur.lastrowid
        cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                    (cid, sid, "Open", "Complaint registered by student.", created))
        if staff:
            cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                        (cid, 1, "Assigned", "Assigned by warden.", ts(h - 1)))
        if status in ("In Progress", "Resolved", "Closed"):
            cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                        (cid, staff, "In Progress", "Work started.", ts(h - 2)))
        if status in ("Resolved", "Closed"):
            cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                        (cid, staff, "Resolved", "Issue fixed.", resolved))
        if status == "Closed":
            cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                        (cid, sid, "Closed", f"Closed by student with rating {rating}/5.", ts(h - 12)))
        if status == "Rejected":
            cur.execute("INSERT INTO complaint_updates (complaint_id,user_id,status,remark,created_at) VALUES (?,?,?,?,?)",
                        (cid, 1, "Rejected", "Duplicate of an earlier complaint.", ts(h - 3)))

    cur.execute("UPDATE rooms SET status='Under Maintenance' WHERE room_no='A204'")
    cur.executemany("INSERT INTO notices (title,body,created_by,created_at) VALUES (?,?,?,?)", [
        ("Water supply interruption", "Water supply will be off on Sunday 10 AM – 1 PM for tank cleaning.", 1, ts(10)),
        ("Pest control drive", "Pest control for all rooms of Block B on Saturday. Keep food items sealed.", 1, ts(48)),
        ("Hostel day", "Hostel day celebrations on 20th. All residents are requested to participate.", 1, ts(96)),
    ])
    con.commit()
    con.close()
    print("Database created: hostel.db")
    print("Logins ->  admin: warden@hostel.com / admin123")
    print("           staff: electrician@hostel.com / staff123")
    print("         student: student@hostel.com / student123")


if __name__ == "__main__":
    random.seed(1)
    main()
