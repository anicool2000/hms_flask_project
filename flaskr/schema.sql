PRAGMA foreign_keys = OFF;

-- Drop views / triggers first
DROP VIEW IF EXISTS doctor_schedule;
DROP VIEW IF EXISTS patient_history;

DROP TRIGGER IF EXISTS trg_after_insert_appointment_update_slots;
DROP TRIGGER IF EXISTS trg_after_update_appointment_log_cancel;

-- Drop tables (reverse dependency order)
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS lab_tests;
DROP TABLE IF EXISTS appointment;
DROP TABLE IF EXISTS schedule;
DROP TABLE IF EXISTS specialties;
DROP TABLE IF EXISTS patient;
DROP TABLE IF EXISTS doctor;
DROP TABLE IF EXISTS admin;
DROP TABLE IF EXISTS webuser;

PRAGMA foreign_keys = ON;

-- Core user table
CREATE TABLE webuser (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username  TEXT NOT NULL UNIQUE,
    password  TEXT NOT NULL,
    usertype  TEXT NOT NULL CHECK (usertype IN ('a','d','p'))
);

-- Admin table
CREATE TABLE admin (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email     TEXT,
    FOREIGN KEY (user_id) REFERENCES webuser(id) ON DELETE CASCADE
);

-- Specialties
CREATE TABLE specialties (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT
);

-- Doctor table
CREATE TABLE doctor (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL UNIQUE,
    full_name   TEXT NOT NULL,
    email       TEXT,
    specialty_id INTEGER,
    FOREIGN KEY (user_id) REFERENCES webuser(id) ON DELETE CASCADE,
    FOREIGN KEY (specialty_id) REFERENCES specialties(id)
);

-- Patient table
CREATE TABLE patient (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL UNIQUE,
    full_name    TEXT NOT NULL,
    date_of_birth TEXT,
    gender       TEXT,
    phone        TEXT,
    FOREIGN KEY (user_id) REFERENCES webuser(id) ON DELETE CASCADE
);

-- Schedule table
CREATE TABLE schedule (
    scheduleid      INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id       INTEGER NOT NULL,
    sched_date      TEXT NOT NULL,   -- ISO date string
    start_time      TEXT NOT NULL,   -- HH:MM
    end_time        TEXT NOT NULL,   -- HH:MM
    room            TEXT,
    max_slots       INTEGER NOT NULL CHECK (max_slots > 0),
    remaining_slots INTEGER NOT NULL CHECK (remaining_slots >= 0),
    FOREIGN KEY (doctor_id) REFERENCES doctor(id) ON DELETE CASCADE
);

-- Appointment table
CREATE TABLE appointment (
    appoid        INTEGER PRIMARY KEY AUTOINCREMENT,
    scheduleid    INTEGER NOT NULL,
    pid           INTEGER NOT NULL,
    apponum       INTEGER NOT NULL,
    status        TEXT NOT NULL DEFAULT 'Booked',
    cancel_reason TEXT,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scheduleid) REFERENCES schedule(scheduleid) ON DELETE CASCADE,
    FOREIGN KEY (pid)        REFERENCES patient(id) ON DELETE CASCADE,
    -- No double booking: same schedule, same appointment number not allowed
    UNIQUE (scheduleid, apponum)
);

-- Lab tests table
CREATE TABLE lab_tests (
    test_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    pid        INTEGER NOT NULL,
    test_date  TEXT NOT NULL,
    test_type  TEXT NOT NULL,
    result_xml TEXT,
    FOREIGN KEY (pid) REFERENCES patient(id) ON DELETE CASCADE
);

-- Audit log table
CREATE TABLE audit_log (
    log_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    appoid        INTEGER NOT NULL,
    log_timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    action_type   TEXT NOT NULL,
    reason        TEXT,
    FOREIGN KEY (appoid) REFERENCES appointment(appoid) ON DELETE CASCADE
);

-- Trigger: After insert appointment, decrement remaining_slots
CREATE TRIGGER trg_after_insert_appointment_update_slots
AFTER INSERT ON appointment
BEGIN
    UPDATE schedule
    SET remaining_slots = remaining_slots - 1
    WHERE scheduleid = NEW.scheduleid;
END;

-- Trigger: After update appointment -> log cancellation
CREATE TRIGGER trg_after_update_appointment_log_cancel
AFTER UPDATE OF status ON appointment
WHEN NEW.status = 'Cancelled' AND OLD.status <> 'Cancelled'
BEGIN
    INSERT INTO audit_log (appoid, action_type, reason)
    VALUES (
        NEW.appoid,
        'Cancelled',
        COALESCE(NEW.cancel_reason, 'Status set to Cancelled')
    );
END;

-- View: doctor_schedule
CREATE VIEW doctor_schedule AS
SELECT
    d.id            AS doctor_id,
    d.full_name     AS doctor_name,
    sp.name         AS specialty_name,
    s.scheduleid,
    s.sched_date,
    s.start_time,
    s.end_time,
    s.max_slots,
    s.remaining_slots,
    a.appoid,
    a.pid           AS patient_id,
    a.apponum,
    a.status        AS appointment_status
FROM doctor d
JOIN schedule s ON d.id = s.doctor_id
LEFT JOIN appointment a ON s.scheduleid = a.scheduleid
LEFT JOIN specialties sp ON d.specialty_id = sp.id;

-- View: patient_history
CREATE VIEW patient_history AS
SELECT
    p.id           AS patient_id,
    p.full_name    AS patient_name,
    p.date_of_birth,
    p.gender,
    a.appoid,
    a.status       AS appointment_status,
    a.created_at,
    s.scheduleid,
    s.sched_date,
    s.start_time,
    s.end_time,
    d.id           AS doctor_id,
    d.full_name    AS doctor_name,
    sp.name        AS specialty_name,
    lt.test_id,
    lt.test_date,
    lt.test_type,
    lt.result_xml
FROM patient p
LEFT JOIN appointment a ON p.id = a.pid
LEFT JOIN schedule s ON a.scheduleid = s.scheduleid
LEFT JOIN doctor d ON s.doctor_id = d.id
LEFT JOIN specialties sp ON d.specialty_id = sp.id
LEFT JOIN lab_tests lt ON p.id = lt.pid;
