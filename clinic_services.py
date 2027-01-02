"""Clinic service operations: scoped recovery, confirmed records and portable visit summaries."""
from datetime import date
from uuid import UUID
from html import escape

def submit_once(db, payload, request_id):
    """Recover the same scoped request if a response was lost, never use a queue token as identity."""
    try:
        request_id = str(UUID(str(request_id)))
    except (ValueError, TypeError, AttributeError):
        return None
    try:
        result = db.table("consultations").insert(dict(payload, client_request_id=request_id)).execute()
        if result.data and len(result.data) == 1:
            row = result.data[0]
            if row.get("id") is not None and row.get("token_number") is not None:
                return row
    except Exception:
        pass
    try:
        result = db.table("consultations").select("id,token_number").eq("client_request_id", request_id).limit(1).execute()
        if result.data and len(result.data) == 1:
            row = result.data[0]
            if row.get("id") is not None and row.get("token_number") is not None:
                return row
    except Exception:
        pass
    return None

def approved_slip_html(visit, demo=False):
    """A stand-alone printable, bilingual document; all clinical fields are escaped."""
    rx = visit.get("prescription") or {}
    if rx.get("approved") is not True:
        raise ValueError("Unapproved slip")
    e = lambda value: escape("" if value is None else str(value), quote=True)
    translated = rx.get("translated") or {}
    rows = []
    translations = translated.get("medicines") or []
    for index, med in enumerate(rx.get("medicines_english") or []):
        instruction = (translations[index].get("patient_instruction_native", "")
                       if index < len(translations) and translations[index].get("medicine_name_english") == med.get("name")
                       else "Confirm patient-language instructions with the clinic.")
        rows.append("<tr><td>"+e(med.get("name"))+"</td><td>"+e(med.get("schedule"))+
                    "</td><td>"+e(med.get("timing"))+"</td><td>"+e(med.get("days"))+
                    "</td><td>"+e(instruction)+"</td></tr>")
    labs = ", ".join(str(x) for x in (visit.get("lab_tests") or []))
    token = e(100 + int(visit["token_number"]))
    demo_banner = ("<p class='demo'>DEMONSTRATION — NOT A MEDICAL DOCUMENT</p>" if demo else
                   "<p class='demo'>Earlier visit record: confirm translations with the clinic.</p>" if not rx.get("approved_at") else "")
    return ("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Medica AI — Visit summary</title><style>
body{font:16px system-ui,sans-serif;max-width:850px;margin:32px auto;padding:20px;color:#123c3c}
h1{color:#00796c;margin-bottom:0}h2{font-size:20px;margin-top:30px}p,td{white-space:pre-wrap;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #c6d7d3;text-align:left;padding:10px}
th{background:#e7f2ee}.demo{background:#fff2d0;padding:12px;font-weight:bold}
@media print{body{margin:0;max-width:100%}}@media(max-width:550px){table{display:block;overflow-x:auto}}
</style><body><h1>Medica AI</h1><p>Doctor-reviewed visit summary · T-"""+token+"""</p>"""+demo_banner+
    "<p>Patient: "+e(visit.get("patient_name"))+"</p><h2>Clinician's care plan</h2><p>"+
    e(rx.get("clinician_notes"))+"</p><h2>Medicines</h2><table><thead><tr><th>Medicine</th><th>Schedule</th><th>Timing / route</th><th>Days</th><th>Patient-language instructions</th></tr></thead><tbody>"+
    "".join(rows)+"</tbody></table><h2>Tests</h2><p>"+e(labs)+"</p><h2>Follow-up</h2><p>"+
    e(rx.get("follow_up_english"))+"</p><p>"+e(translated.get("follow_up_native"))+"</p><p>"+
    ("Clinician-selected follow-up date: "+e(rx.get("follow_up_date")) if rx.get("follow_up_date") else "")+
    "</p><hr><p>Keep this private. Contact your clinic for clarification. This document is not emergency dispatch.</p></body></html>")

def calendar_reminder(value):
    """Generic all-day reminder; omit patient identity and medical content."""
    d = date.fromisoformat(value)
    from uuid import uuid4
    from datetime import datetime, timezone
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Medica AI//Follow-up//EN\r\n"
            "BEGIN:VEVENT\r\nUID:"+str(uuid4())+"@medica\r\n"
            "DTSTAMP:"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"\r\n"
            "DTSTART;VALUE=DATE:"+d.strftime("%Y%m%d")+"\r\nSUMMARY:Clinic follow-up\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n")
