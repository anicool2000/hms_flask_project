from flask import (
    Blueprint, render_template, g, request, flash, redirect, url_for, Response
)

from .auth import login_required, role_required
from .db import get_db
from .xml_tools import export_ehr, import_lab_results

bp = Blueprint("doctor", __name__, url_prefix="/doctor")


@bp.route("/schedule")
@login_required
@role_required("d")
def schedule_view():
    db = get_db()
    doctor_id = g.role_ids.get("doctor_id")
    if doctor_id is None:
        flash("Your login is not linked to a doctor record.")
        return redirect(url_for("index"))

    rows = db.execute(
        """
        SELECT s.scheduleid, s.sched_date, s.start_time, s.end_time,
               s.room, s.max_slots, s.remaining_slots,
               COUNT(a.appoid) AS booked
        FROM schedule s
        LEFT JOIN appointment a ON s.scheduleid = a.scheduleid
        WHERE s.doctor_id = ?
        GROUP BY s.scheduleid
        ORDER BY s.sched_date, s.start_time;
        """
        ,
        (doctor_id,),
    ).fetchall()
    return render_template("doctor/schedule_view.html", schedules=rows)


@bp.route("/ehr_export", methods=("GET", "POST"))
@login_required
@role_required("d")
def patient_ehr_export():
    db = get_db()
    if request.method == "POST":
        # Export EHR
        if "export_patient_id" in request.form:
            pid = request.form.get("export_patient_id")
            if not pid:
                flash("Patient ID is required for EHR export.")
                return redirect(url_for("doctor.patient_ehr_export"))

            xml_bytes = export_ehr(int(pid))
            if xml_bytes is None:
                flash("No data found for this patient.")
                return redirect(url_for("doctor.patient_ehr_export"))

            return Response(
                xml_bytes,
                mimetype="application/xml",
                headers={
                    "Content-Disposition": f'attachment; filename="ehr_patient_{pid}.xml"'
                },
            )

        # Import lab results
        file = request.files.get("lab_xml")
        if not file or file.filename == "":
            flash("Please choose an XML file to upload.")
            return redirect(url_for("doctor.patient_ehr_export"))

        try:
            xml_content = file.read()
            count = import_lab_results(xml_content)
            db.commit()
            flash(f"Imported {count} lab test records from XML.")
        except Exception as exc:  # simple error feedback
            flash(f"Failed to import lab results: {exc!r}")

        return redirect(url_for("doctor.patient_ehr_export"))

    # Simple list of patients for convenience
    patients = db.execute(
        "SELECT id, full_name FROM patient ORDER BY full_name;"
    ).fetchall()
    return render_template(
        "doctor/patient_ehr_export.html",
        patients=patients,
    )
