"""Presentation helpers. Only static application copy belongs in the HTML."""
from base64 import b64encode
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent


def navigation():
    art = b64encode((ROOT / "clinic.svg").read_bytes()).decode("ascii")
    css = (ROOT / "clinic.css").read_text(encoding="utf8")
    st.html("<style>" + css.replace("CLINIC_ART", art) + "</style>")
    with st.container(key="navbar"):
        brand, menu = st.columns([1, 2], vertical_alignment="center")
        with brand:
            st.html("""<div class="brand"><span>✚</span>Medica<em>AI</em></div>""")
        with menu:
            return st.radio("Switch View", ["Check-in", "Doctor", "My slip"],
                            horizontal=True, label_visibility="collapsed")


def banner(kicker, title, detail):
    st.html(f"""<section class="hero"><strong>{kicker}</strong>
        <h1>{title}</h1><p>{detail}</p></section>""")


def progress(step):
    labels = ["Your details", "Symptoms", "Clinic token"]
    items = "".join(
        f'<div class="{"current" if i == step else "past" if i < step else ""}">'
        f'<b>{i if i >= step else "✓"}</b>{label}</div>'
        for i, label in enumerate(labels, 1)
    )
    st.html(f'<div class="progress">{items}</div>')
