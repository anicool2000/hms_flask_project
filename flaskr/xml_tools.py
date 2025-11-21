from xml.etree.ElementTree import Element, SubElement, tostring
import xml.etree.ElementTree as ET

from .db import get_db


def export_ehr(patient_id: int) -> bytes | None:
    """
    Export patient's complete history as hierarchical XML using the patient_history view.
    Returns XML bytes or None if no data.
    """
    db = get_db()

    patient = db.execute(
        "SELECT id, full_name, date_of_birth, gender FROM patient WHERE id = ?",
        (patient_id,),
    ).fetchone()
    if patient is None:
        return None

    rows = db.execute(
        """
        SELECT * FROM patient_history
        WHERE patient_id = ?
        ORDER BY sched_date, test_date
        """
        ,
        (patient_id,),
    ).fetchall()

    root = Element("PatientEHR")
    SubElement(root, "PatientId").text = str(patient["id"])
    SubElement(root, "FullName").text = patient["full_name"]
    if patient["date_of_birth"]:
        SubElement(root, "DateOfBirth").text = str(patient["date_of_birth"])
    if patient["gender"]:
        SubElement(root, "Gender").text = str(patient["gender"])

    appts_el = SubElement(root, "Appointments")
    labs_el = SubElement(root, "LabTests")

    seen_appointments = set()
    seen_tests = set()

    for r in rows:
        # Appointments
        if r["appoid"] is not None and r["appoid"] not in seen_appointments:
            seen_appointments.add(r["appoid"])
            a_el = SubElement(appts_el, "Appointment")
            SubElement(a_el, "AppointmentId").text = str(r["appoid"])
            SubElement(a_el, "Status").text = str(r["appointment_status"])
            if r["sched_date"]:
                SubElement(a_el, "Date").text = str(r["sched_date"])
            if r["start_time"]:
                SubElement(a_el, "StartTime").text = str(r["start_time"])
            if r["end_time"]:
                SubElement(a_el, "EndTime").text = str(r["end_time"])
            if r["doctor_name"]:
                SubElement(a_el, "DoctorName").text = str(r["doctor_name"])
            if r["specialty_name"]:
                SubElement(a_el, "Specialty").text = str(r["specialty_name"])

        # Lab tests
        if r["test_id"] is not None and r["test_id"] not in seen_tests:
            seen_tests.add(r["test_id"])
            lt_el = SubElement(labs_el, "LabTest")
            SubElement(lt_el, "TestId").text = str(r["test_id"])
            SubElement(lt_el, "TestDate").text = str(r["test_date"])
            SubElement(lt_el, "TestType").text = str(r["test_type"])
            # Embed the raw XML if present; otherwise store text
            if r["result_xml"]:
                # parsed as nested XML
                try:
                    nested = ET.fromstring(r["result_xml"])
                    lt_el.append(nested)
                except ET.ParseError:
                    SubElement(lt_el, "Result").text = r["result_xml"]

    return tostring(root, encoding="utf-8", xml_declaration=True)


def import_lab_results(xml_content: bytes) -> int:
    """
    Parse XML lab results and insert into lab_tests table.
    Expected simple format, e.g.:

    <LabResults patient_id="1">
      <LabTest>
        <TestDate>2025-01-01</TestDate>
        <TestType>Blood</TestType>
        <Result>Hemoglobin normal</Result>
      </LabTest>
      ...
    </LabResults>

    Returns number of inserted rows.
    """
    db = get_db()
    root = ET.fromstring(xml_content)

    # patient id can be attribute or inner element
    patient_id = root.get("patient_id")
    if patient_id is None:
        patient_id = root.findtext("PatientId")
    if patient_id is None:
        raise ValueError("XML must include patient_id attribute or <PatientId> element.")

    pid = int(patient_id)
    count = 0

    for lt_el in root.findall(".//LabTest"):
        test_date = lt_el.findtext("TestDate") or ""
        test_type = lt_el.findtext("TestType") or ""
        result_node = lt_el.find("Result")

        if result_node is not None and len(result_node) == 0:
            # simple text
            result_xml = result_node.text or ""
        else:
            # store the whole LabTest subtree as XML
            result_xml = ET.tostring(lt_el, encoding="unicode")

        if not test_type:
            # skip invalid rows
            continue

        db.execute(
            """
            INSERT INTO lab_tests (pid, test_date, test_type, result_xml)
            VALUES (?, ?, ?, ?)
            """
            ,
            (pid, test_date, test_type, result_xml),
        )
        count += 1

    return count
