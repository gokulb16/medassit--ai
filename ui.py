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
        brand, menu = st.columns([1, 3], vertical_alignment="center")
        with brand:
            st.html("""<a class="brand" href="/" target="_self" style="text-decoration:none;color:#123c3c"><span>✚</span>Medica<em>AI</em></a>""")
        with menu:
            views = ["Check-in", "Doctor", "My slip", "Find care", "Schedule"]
            initial = {"checkin":0,"doctor":1,"slip":2,"care":3,"schedule":4}.get(st.query_params.get("clinic"),0)
            return st.radio("Switch View", views, index=initial,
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


def browser_speech(text, lang):
    """Client speech synthesis. No health information is sent to a server by this app."""
    import json
    data = json.dumps({"text": text, "lang": lang}, ensure_ascii=True).replace("<", "\\u003c")
    st.iframe("""<div style="display:flex;gap:10px;align-items:center;font:14px system-ui">
      <button id="speak" style="cursor:pointer;border:1px solid #008577;border-radius:10px;padding:10px;background:white;color:#00665d;font-weight:600">Listen / கேளுங்கள்</button>
      <button id="stop" style="cursor:pointer;border:1px solid #b8c9c6;border-radius:10px;padding:10px;background:white">Stop</button>
      <span id="status" role="status"></span></div>
      <script>const data = """+data+""";
      const status=document.getElementById('status');
      document.getElementById('speak').onclick=()=>{
        if(!('speechSynthesis' in window)){status.textContent='Speech not available on this device.';return;}
        const lang=data.lang.split('-')[0];
        const voices=speechSynthesis.getVoices();
        const voice=voices.find(v=>v.localService && v.lang.toLowerCase().startsWith(lang));
        if(!voice){status.textContent='No local voice for this language. Read the text or ask staff.';return;}
        speechSynthesis.cancel();
        const u=new SpeechSynthesisUtterance(data.text);u.voice=voice;u.lang=data.lang;
        u.onerror=()=>{status.textContent='Playback failed; please read the text.';};
        status.textContent='';speechSynthesis.speak(u);
      };
      document.getElementById('stop').onclick=()=>{if('speechSynthesis' in window)speechSynthesis.cancel()};
      window.addEventListener('pagehide',()=>{if('speechSynthesis' in window)speechSynthesis.cancel()});
      </script>""", height=72, alt="Listen to the latest message using device speech")
