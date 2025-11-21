from flask import (
    Blueprint, render_template, g, request, redirect, url_for, flash
)

from .auth import login_required, role_required
from .db import get_db

bp = Blueprint("patient", __name__, url_prefix="/patient")


@bp.route("/book", methods=("GET", "POST"))
@login_required
@role_required("p")
def appointment_form():
    db = get_db()
    patient_id = g.role_ids.get("patient_id")
    if patient_id is None:
        flash("Your login is not linked to a patient record.")
        return redirect(url_for("index"))

    if request.method == "POST":
        scheduleid = request.form.get("scheduleid")
        if not scheduleid:
            flash("Please select a schedule.")
        else:
            # Get next appointment number inside that schedule
            row = db.execute(
                "SELECT COALESCE(MAX(apponum), 0) + 1 AS next_num "
                "FROM appointment WHERE scheduleid = ?",
                (scheduleid,),
            ).fetchone()
            next_num = row["next_num"]

            # Insert appointment (trigger will decrement remaining_slots)
            db.execute(
                """
                INSERT INTO appointment (scheduleid, pid, apponum, status)
                VALUES (?, ?, ?, 'Booked')
                """
                ,
                (scheduleid, patient_id, next_num),
            )
            db.commit()
            flash("Appointment booked successfully.")
        return redirect(url_for("patient.appointment_form"))

    # Show only schedules with remaining slots
    schedules = db.execute(
        """
        SELECT s.scheduleid, s.sched_date, s.start_time, s.end_time,
               s.room, s.remaining_slots,
               d.full_name AS doctor_name
        FROM schedule s
        JOIN doctor d ON s.doctor_id = d.id
        WHERE s.remaining_slots > 0
        ORDER BY s.sched_date, s.start_time;
        """
    ).fetchall()
    return render_template("patient/appointment_form.html", schedules=schedules)


@bp.route("/my_appointments")
@login_required
@role_required("p")
def my_appointments():
    db = get_db()
    patient_id = g.role_ids.get("patient_id")
    if patient_id is None:
        flash("Your login is not linked to a patient record.")
        return redirect(url_for("index"))

    rows = db.execute(
        """
        SELECT a.appoid, a.status, a.apponum, a.created_at,
               s.sched_date, s.start_time, s.end_time, s.room,
               d.full_name AS doctor_name
        FROM appointment a
        JOIN schedule s ON a.scheduleid = s.scheduleid
        JOIN doctor d ON s.doctor_id = d.id
        WHERE a.pid = ?
        ORDER BY s.sched_date, s.start_time;
        """
        ,
        (patient_id,),
    ).fetchall()
    return render_template("patient/my_appointments.html", appointments=rows)


@bp.route("/cancel/<int:appoid>", methods=("POST",))
@login_required
@role_required("p")
def cancel_appointment(appoid):
    """Simple cancellation; trigger logs to audit_log."""
    db = get_db()
    reason = "Cancelled by patient"
    db.execute(
        """
        UPDATE appointment
        SET status = 'Cancelled', cancel_reason = ?
        WHERE appoid = ?
        """
        ,
        (reason, appoid),
    )
    db.commit()
    flash("Appointment cancelled.")
    return redirect(url_for("patient.my_appointments"))
