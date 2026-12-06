-- Hostel Maintenance and Room Issue Tracker : database schema (SQLite)

DROP TABLE IF EXISTS complaint_updates;
DROP TABLE IF EXISTS complaints;
DROP TABLE IF EXISTS notices;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS rooms;

CREATE TABLE rooms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    room_no     TEXT    NOT NULL UNIQUE,
    block       TEXT    NOT NULL,
    floor       INTEGER NOT NULL DEFAULT 0,
    capacity    INTEGER NOT NULL DEFAULT 2,
    room_type   TEXT    NOT NULL DEFAULT 'Non-AC',
    status      TEXT    NOT NULL DEFAULT 'Available'   -- Available | Under Maintenance
);

CREATE TABLE users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('student','staff','admin')),
    phone           TEXT,
    reg_no          TEXT,                 -- students only
    specialization  TEXT,                 -- staff only (Electrical, Plumbing ...)
    room_id         INTEGER REFERENCES rooms(id) ON DELETE SET NULL,
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE complaints (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_no    TEXT NOT NULL UNIQUE,
    student_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    room_id      INTEGER REFERENCES rooms(id) ON DELETE SET NULL,
    category     TEXT NOT NULL,
    title        TEXT NOT NULL,
    description  TEXT NOT NULL,
    priority     TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low','Medium','High','Urgent')),
    status       TEXT NOT NULL DEFAULT 'Open'
                 CHECK (status IN ('Open','Assigned','In Progress','Resolved','Closed','Rejected')),
    assigned_to  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    image        TEXT,
    rating       INTEGER CHECK (rating BETWEEN 1 AND 5),
    feedback     TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    resolved_at  TEXT
);

CREATE TABLE complaint_updates (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id  INTEGER NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    user_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    status        TEXT NOT NULL,
    remark        TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE notices (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    body        TEXT NOT NULL,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX idx_complaints_status   ON complaints(status);
CREATE INDEX idx_complaints_student  ON complaints(student_id);
CREATE INDEX idx_complaints_assigned ON complaints(assigned_to);
