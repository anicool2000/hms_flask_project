from flask import (
    Blueprint, render_template, request, redirect, url_for, flash
)

from .auth import login_required, role_required
from .db import get_db

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/dashboard")
@login_required
@role_required("a")
def dashboard():
    db = get_db()
    # Metric: appointments per doctor
    rows = db.execute(
        """
        SELECT d.full_name AS doctor_name,
               COUNT(a.appoid) AS total_appointments
        FROM doctor d
        LEFT JOIN schedule s ON d.id = s.doctor_id
        LEFT JOIN appointment a ON s.scheduleid = a.scheduleid
        GROUP BY d.id
        ORDER BY total_appointments DESC;
        """
    ).fetchall()

    labels = [r["doctor_name"] for r in rows]
    values = [int(r["total_appointments"] or 0) for r in rows]

    return render_template(
        "admin/dashboard.html",
        labels=labels,
        values=values,
    )


# ---------- Doctor CRUD ----------

@bp.route("/doctors", methods=("GET", "POST"))
@login_required
@role_required("a")
def manage_doctors():
    db = get_db()
    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        email = request.form.get("email", "").strip()
        specialty_id = request.form.get("specialty_id") or None

        if not full_name:
            flash("Doctor name is required.")
        else:
            db.execute(
                "INSERT INTO doctor (user_id, full_name, email, specialty_id) "
                "VALUES (NULL, ?, ?, ?)",
                (full_name, email, specialty_id),
            )
            db.commit()
            flash("Doctor created (not linked to a login account).")

        return redirect(url_for("admin.manage_doctors"))

    doctors = db.execute(
        """
        SELECT d.id, d.full_name, d.email, s.name AS specialty_name
        FROM doctor d
        LEFT JOIN specialties s ON d.specialty_id = s.id
        ORDER BY d.full_name;
        """
    ).fetchall()
    specialties = db.execute(
        "SELECT id, name FROM specialties ORDER BY name;"
    ).fetchall()
    return render_template(
        "admin/crud_doctor.html",
        doctors=doctors,
        specialties=specialties,
        editing=None,
    )


@bp.route("/doctors/<int:id>/edit", methods=("GET", "POST"))
@login_required
@role_required("a")
def edit_doctor(id):
    db = get_db()
    doctor = db.execute(
        "SELECT * FROM doctor WHERE id = ?", (id,)
    ).fetchone()
    if doctor is None:
        flash("Doctor not found.")
        return redirect(url_for("admin.manage_doctors"))

    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        email = request.form.get("email", "").strip()
        specialty_id = request.form.get("specialty_id") or None

        if not full_name:
            flash("Doctor name is required.")
        else:
            db.execute(
                "UPDATE doctor SET full_name = ?, email = ?, specialty_id = ? "
                "WHERE id = ?",
                (full_name, email, specialty_id, id),
            )
            db.commit()
            flash("Doctor updated.")
            return redirect(url_for("admin.manage_doctors"))

    doctors = db.execute(
        """
        SELECT d.id, d.full_name, d.email, s.name AS specialty_name
        FROM doctor d
        LEFT JOIN specialties s ON d.specialty_id = s.id
        ORDER BY d.full_name;
        """
    ).fetchall()
    specialties = db.execute(
        "SELECT id, name FROM specialties ORDER BY name;"
    ).fetchall()
    return render_template(
        "admin/crud_doctor.html",
        doctors=doctors,
        specialties=specialties,
        editing=doctor,
    )


@bp.route("/doctors/<int:id>/delete", methods=("POST",))
@login_required
@role_required("a")
def delete_doctor(id):
    db = get_db()
    db.execute("DELETE FROM doctor WHERE id = ?", (id,))
    db.commit()
    flash("Doctor deleted.")
    return redirect(url_for("admin.manage_doctors"))


# ---------- Schedule CRUD ----------

@bp.route("/schedules", methods=("GET", "POST"))
@login_required
@role_required("a")
def manage_schedules():
    db = get_db()
    if request.method == "POST":
        doctor_id = request.form.get("doctor_id")
        sched_date = request.form.get("sched_date")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")
        room = request.form.get("room", "").strip()
        max_slots = request.form.get("max_slots", "0")

        if not (doctor_id and sched_date and start_time and end_time):
            flash("Doctor, date, and time are required.")
        else:
            max_slots_int = int(max_slots)
            db.execute(
                """
                INSERT INTO schedule
                (doctor_id, sched_date, start_time, end_time, room,
                 max_slots, remaining_slots)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """
                ,
                (
                    doctor_id,
                    sched_date,
                    start_time,
                    end_time,
                    room,
                    max_slots_int,
                    max_slots_int,
                ),
            )
            db.commit()
            flash("Schedule session created.")
        return redirect(url_for("admin.manage_schedules"))

    schedules = db.execute(
        """
        SELECT s.scheduleid, s.sched_date, s.start_time, s.end_time,
               s.room, s.max_slots, s.remaining_slots,
               d.full_name AS doctor_name
        FROM schedule s
        JOIN doctor d ON s.doctor_id = d.id
        ORDER BY s.sched_date, s.start_time;
        """
    ).fetchall()
    doctors = db.execute(
        "SELECT id, full_name FROM doctor ORDER BY full_name;"
    ).fetchall()
    return render_template(
        "admin/crud_schedule.html",
        schedules=schedules,
        doctors=doctors,
    )


@bp.route("/schedules/<int:scheduleid>/delete", methods=("POST",))
@login_required
@role_required("a")
def delete_schedule(scheduleid):
    db = get_db()
    db.execute("DELETE FROM schedule WHERE scheduleid = ?", (scheduleid,))
    db.commit()
    flash("Schedule deleted.")
    return redirect(url_for("admin.manage_schedules"))
