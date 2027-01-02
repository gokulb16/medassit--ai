"""Build a self-contained walkthrough from the same frontend as the booking portal."""
from base64 import b64encode
from pathlib import Path
import json
from intake_prompts import INTRO, LANGS, TOPICS, SPECIAL
from clinic_runtime import QUESTIONS
from safeguards import ALERT, SIGNS

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "portal"


def practice_code():
    bank={}
    example=["I have a fever since yesterday.","நேற்று முதல் காய்ச்சல் உள்ளது.","मुझे कल से बुखार है।","నిన్నటి నుంచి జ్వరం ఉంది.","ഇന്നലെ മുതൽ പനി ഉണ്ട്."]
    for i,lang in enumerate(LANGS):
        item=dict(zip(["start","impact","history","medicines","other"],QUESTIONS[lang]))
        item.update({key:items[i] for key,items in SPECIAL.items()})
        bank[lang]=dict(item,concern=INTRO[i],alert=ALERT[lang],example=example[i])
    copy=json.dumps(dict(bank=bank,signs=SIGNS,topics=TOPICS),ensure_ascii=False)
    return "window.intakeCopy = "+copy+";\n"+(ROOT/"practice_intake.js").read_text(encoding="utf-8")+"\n"+(ROOT/"practice.js").read_text(encoding="utf-8")


def build():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = html.replace('<link rel="preload" href="/assets/consultation.webp" as="image">', '')
    css = (WEB / "app.css").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="/assets/app.css">', f'<style>{css}</style>')
    for marker, path in [('<!-- PREVIEW -->', ROOT / "practice.js"),
                         ('<script src="/assets/app.js"></script>', WEB / "app.js")]:
        script = practice_code() if path.name == "practice.js" else path.read_text(encoding="utf-8")
        assert "</script>" not in script.lower() and marker in html
        html = html.replace(marker, f'<script>{script}</script>')
    image = b64encode((WEB / "consultation.webp").read_bytes()).decode("ascii")
    html = html.replace("/assets/consultation.webp", "data:image/webp;base64," + image)
    return html


if __name__ == "__main__":
    (ROOT / "Open-Practice.html").write_text(build(), encoding="utf-8")
