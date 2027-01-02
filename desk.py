"""Streamlit staff workspace backed by the same ledger as the portal and WhatsApp."""

from datetime import timedelta
import streamlit as st
from scheduling import Problem, STATES, now
from portal_config import db_for, connected


def schedule(actor):
    try:
        db = db_for(st.context.cookies.get("medica_visit"))
        visits, slots, leads = db.board(actor)
    except Exception:
        st.warning(
            "Open the booking homepage first, then return to the schedule. If the issue continues, ask the clinic administrator to check storage."
        )
        return

    def act(action, target, expected=None):
        try:
            if action == "publish":
                db.publish(actor, target, expected)
            else:
                db.staff(actor, action, target, expected)
            st.rerun()
        except Problem as e:
            st.warning(str(e))
        except Exception:
            st.error("Change could not be confirmed. Refresh to verify.")

    if not connected():
        st.caption("This schedule contains only practice bookings from this browser.")
    a, b, c = st.columns(3)
    a.metric("Upcoming bookings", sum(v["state"] == "booked" for v in visits))
    b.metric("Arrived", sum(v["state"] == "arrived" for v in visits))
    c.metric("Open times", len(slots))
    st.button("Refresh schedule")
    days, availability, demos = st.tabs(["Appointments", "Manage availability", "Clinic demos"])
    with days:
        st.caption(
            "All times are India Standard Time. Confirm the booking reference with the patient. Marking arrival does not create a clinical record."
        )
        filters = st.columns(2)
        day = filters[0].date_input(
            "Visit date",
            value=None,
            min_value=now().date() - timedelta(days=7),
            format="DD/MM/YYYY",
        )
        ref = filters[1].text_input("Booking reference", max_chars=10).strip().upper()
        rows = [v for v in visits if (not day or v["at"].startswith(str(day))) and ref in v["ref"]]
        if not rows:
            st.info("No appointments match this view.")
        for v in rows:
            with st.container(border=True):
                st.text(
                    f"{v['at'].replace('T',' ')}  ·  {v['ref']}  ·  {v['channel']}  ·  {v['state']}"
                )
                allowed = STATES.get(v["state"], ())
                if allowed:
                    action = st.selectbox(
                        "Update status",
                        ["Choose an action"] + list(allowed),
                        key="desk_action_" + v["ref"],
                    )
                    if st.button(
                        "Confirm change",
                        key="desk_save_" + v["ref"],
                        disabled=action not in allowed,
                    ):
                        act(action, v["ref"], v["at"])
    with availability:
        st.caption(
            "Publish half-hour appointments up to 30 days ahead. Only open, unreserved times appear online."
        )
        day = st.date_input(
            "Schedule date",
            value=now().date() + timedelta(days=1),
            min_value=now().date(),
            max_value=now().date() + timedelta(days=30),
        )
        choices = [f"{h:02d}:{m:02d}" for h in range(24) for m in [0, 30]]
        l, r = st.columns(2)
        tm = l.selectbox("First start (IST)", choices, index=18)
        end = r.selectbox("Last start (IST)", choices[choices.index(tm) :])
        count = choices.index(end) - choices.index(tm) + 1
        st.caption(
            f"Publish {count} half-hour start time(s). This reopens closed times in the interval. Existing reservations stay booked."
        )
        if st.button("Publish times", type="primary"):
            act("publish", f"{day}T{tm}", f"{day}T{end}")
        times = [t for t in slots if t.startswith(str(day))]
        if times:
            chosen = st.selectbox("Open times", times, format_func=lambda v: v[-5:])
            if st.button("Close selected time"):
                act("close", chosen)
        else:
            st.info("No open times for this day.")
    with demos:
        if not leads:
            st.info("No pending demo requests.")
        for lead in leads:
            with st.container(border=True):
                st.text(lead["clinic"] + " · " + lead["email"])
                st.caption("Received " + lead["stamp"][:16].replace("T", " ") + " IST")
                if st.button("Mark as handled", key="desk_lead_" + lead["id"]):
                    act("handled", lead["id"])
