import os
import re
from pathlib import Path
import streamlit as st
from staff_access import allowed_ids
from scheduling import Ledger, digest
from cloud_booking import CloudLedger
from supabase import create_client


def setting(key, default=""):
    try:
        return st.secrets.get(key, os.getenv(key, default))
    except (FileNotFoundError, KeyError):
        return os.getenv(key, default)


def connected():
    return str(setting("MEDICA_LIVE_MODE", "false")).lower() == "true"


def cloud_booking():
    return str(setting("BOOKING_BACKEND", "sqlite")).lower() == "supabase"


def pilot_only():
    return str(setting("MEDICA_PILOT_DATA_ONLY", "false")).lower() == "true"


def clinic_ready():
    return bool(
        connected()
        and all(
            setting(k)
            for k in (
                "SUPABASE_URL",
                "SUPABASE_ANON_KEY",
                "SUPABASE_SERVICE_ROLE_KEY",
                "CLINIC_NAME",
            )
        )
        and setting("SUPABASE_SERVICE_ROLE_KEY") != setting("SUPABASE_ANON_KEY")
        and (pilot_only() or all(setting(k) for k in ("CLINIC_ADDRESS", "CLINIC_PHONE")))
        and (cloud_booking() or (setting("BOOKING_DB") and Path(setting("BOOKING_DB")).is_absolute()))
        and allowed_ids(setting("MEDICA_STAFF_USER_IDS"))
    )


def whatsapp_ready():
    return bool(
        clinic_ready()
        and setting("TWILIO_AUTH_TOKEN")
        and re.fullmatch(r"\+[1-9][0-9]{7,14}", setting("WHATSAPP_NUMBER"))
        and re.fullmatch(r"https://[^\s?#]+/webhooks/whatsapp", setting("WHATSAPP_WEBHOOK_URL"))
        and len(setting("BOOKING_PEPPER")) >= 32
    )


def db_for(cookie):
    if connected():
        if not clinic_ready():
            raise RuntimeError("Missing clinic configuration")
        if cloud_booking():
            return CloudLedger(create_client(setting("SUPABASE_URL"), setting("SUPABASE_SERVICE_ROLE_KEY")))
        return Ledger(setting("BOOKING_DB"), "clinic")
    if not cookie or not re.fullmatch("[a-f0-9]{64}", cookie):
        raise RuntimeError("Open the portal to start a demo.")
    return Ledger(Path(__file__).parent / ".clinic-data/demo.sqlite3", digest(cookie), demo=True)
