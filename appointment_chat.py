"""Patient-initiated WhatsApp and synthetic simulator use the same transactional flow."""

import json
from datetime import timedelta
from scheduling import Problem, now
from safeguards import ALERT, warning_sign

CODES = ("en-IN", "ta-IN", "hi-IN", "te-IN", "ml-IN")
MENU = "1 English · 2 தமிழ் · 3 हिन्दी · 4 తెలుగు · 5 മലയാളം"
# Commands are stable across languages. Numeric replies avoid keyboard/script switching.
WORDS = {
    "en-IN": (
        "Appointment booking only. No medical details. For emergencies in India call 112.",
        "Reply with a number for a 30-minute visit (IST).",
        "More",
        "No slots available. Contact the clinic.",
        "Reply YES to reserve this time and let the clinic store your booking and a coded identifier. BACK to return.",
        "Confirmed",
        "No upcoming appointment. Send BOOK.",
        "Reply YES to cancel. BACK to keep it.",
        "Cancelled",
        "Send BOOK, STATUS, MOVE or CANCEL.",
        "That choice is no longer available. Send STATUS or BOOK.",
        "Your existing visit is unchanged.",
    ),
    "ta-IN": (
        "முன்பதிவு மட்டும். மருத்துவ விவரங்களைப் பகிர வேண்டாம். அவசர உதவி 112.",
        "30 நிமிட சந்திப்புக்கு எண்ணை அனுப்பவும் (IST).",
        "மேலும்",
        "நேரம் இல்லை. மருத்துவமனையைத் தொடர்புகொள்ளவும்.",
        "பதிவு மற்றும் குறியீட்டு அடையாளத்தை சேமித்து நேரத்தை உறுதி செய்ய YES அனுப்பவும். திரும்ப BACK.",
        "உறுதி செய்யப்பட்டது",
        "முன்பதிவு இல்லை. BOOK அனுப்பவும்.",
        "ரத்து செய்ய YES. வைத்திருக்க BACK.",
        "ரத்து செய்யப்பட்டது",
        "BOOK, STATUS, MOVE அல்லது CANCEL அனுப்பவும்.",
        "நேரம் கிடைக்கவில்லை. STATUS அல்லது BOOK அனுப்பவும்.",
        "முந்தைய பதிவு மாறவில்லை.",
    ),
    "hi-IN": (
        "केवल बुकिंग के लिए। स्वास्थ्य की जानकारी न भेजें। आपातकाल में 112।",
        "30 मिनट की मुलाकात के लिए नंबर भेजें (IST)।",
        "और",
        "कोई समय उपलब्ध नहीं है। क्लिनिक से संपर्क करें।",
        "बुकिंग और कोडित पहचान सहेजने और समय तय करने के लिए YES भेजें। वापस जाने के लिए BACK।",
        "पुष्टि हुई",
        "कोई बुकिंग नहीं। BOOK भेजें।",
        "रद्द करने के लिए YES, रखने के लिए BACK।",
        "रद्द हुआ",
        "BOOK, STATUS, MOVE या CANCEL भेजें।",
        "यह विकल्प उपलब्ध नहीं है। STATUS या BOOK भेजें।",
        "पुरानी बुकिंग नहीं बदली।",
    ),
    "te-IN": (
        "బుకింగ్ మాత్రమే. వైద్య వివరాలు పంపవద్దు. అత్యవసర సహాయం 112.",
        "30 నిమిషాల సందర్శన కోసం సంఖ్య పంపండి (IST).",
        "మరిన్ని",
        "సమయం అందుబాటులో లేదు. క్లినిక్‌ను సంప్రదించండి.",
        "బుకింగ్ మరియు కోడ్ గుర్తింపు నిల్వకు అంగీకరించి బుక్ చేయడానికి YES. వెనక్కి BACK.",
        "నిర్ధారించబడింది",
        "బుకింగ్ లేదు. BOOK పంపండి.",
        "రద్దుకు YES. ఉంచడానికి BACK.",
        "రద్దయింది",
        "BOOK, STATUS, MOVE లేదా CANCEL పంపండి.",
        "ఈ సమయం అందుబాటులో లేదు. STATUS లేదా BOOK పంపండి.",
        "పాత బుకింగ్ మారలేదు.",
    ),
    "ml-IN": (
        "ബുക്കിംഗ് മാത്രം. ആരോഗ്യവിവരങ്ങൾ അയക്കരുത്. അടിയന്തര സഹായം 112.",
        "30 മിനിറ്റ് സന്ദർശനത്തിന് നമ്പർ അയക്കുക (IST).",
        "കൂടുതൽ",
        "സമയം ലഭ്യമല്ല. ക്ലിനിക്കുമായി ബന്ധപ്പെടുക.",
        "ബുക്കിങ്ങും കോഡ് തിരിച്ചറിയലും സൂക്ഷിക്കാനും ഉറപ്പിക്കാനും YES അയക്കുക. മടങ്ങാൻ BACK.",
        "സ്ഥിരീകരിച്ചു",
        "ബുക്കിംഗ് ഇല്ല. BOOK അയക്കുക.",
        "റദ്ദാക്കാൻ YES. നിലനിർത്താൻ BACK.",
        "റദ്ദാക്കി",
        "BOOK, STATUS, MOVE അല്ലെങ്കിൽ CANCEL അയക്കുക.",
        "സമയം ലഭ്യമല്ല. STATUS അല്ലെങ്കിൽ BOOK അയക്കുക.",
        "മുമ്പത്തെ ബുക്കിംഗ് മാറിയിട്ടില്ല.",
    ),
}


def describe(row):
    return f"{row['at'].replace('T',' ')} IST · {row['ref']} · {row['state']}"


def step(db, c, owner, msg, s):
    lang = s.get("lang", "en-IN")
    clean = {"lang": lang}
    w = WORDS[lang]
    name = msg.strip().upper()
    if warning_sign(msg) or name in ("SOS", "EMERGENCY", "112"):
        return clean, ALERT[lang]
    old = db.current(c, owner)
    if name in ("LANG", "LANGUAGE", "HI", "HELLO", "START") or (not s and name == "BOOK"):
        return {"lang": lang, "phase": "language"}, w[0] + "\n" + MENU
    if s.get("phase") == "language" and name in ("1", "2", "3", "4", "5"):
        lang = CODES[int(name) - 1]
        clean = {"lang": lang}
        w = WORDS[lang]
        name = "BOOK"
    if name in ("STATUS", "BACK") or name == "BOOK" and old:
        return clean, (describe(old) + "\n" + w[9]) if old else w[6]
    if name in ("CANCEL", "MOVE") and not old:
        return clean, w[6]
    if name == "CANCEL":
        return (
            dict(clean, phase="confirm", action="cancel", ref=old["ref"], previous=old["at"]),
            describe(old) + "\n" + w[7],
        )
    if name in ("BOOK", "MOVE") or (s.get("phase") == "pick" and name == "0"):
        start = s["next"] if name == "0" else 0
        available = db.available(c)
        if not available:
            return clean, w[3]
        if start >= len(available):
            start = 0
        opts = available[start : start + 6]
        text = (
            w[0]
            + "\n"
            + w[1]
            + "\n"
            + "\n".join(f"{i}. {t.replace('T',' ')}" for i, t in enumerate(opts, 1))
        )
        if len(available) > 6:
            text += "\n0. " + w[2]
        return (
            dict(
                clean,
                phase="pick",
                options=opts,
                next=start + 6,
                action="move" if old else "book",
                ref=old["ref"] if old else "",
                previous=old["at"] if old else "",
            ),
            text,
        )
    if s.get("phase") == "pick" and name in tuple(str(i) for i in range(1, len(s["options"]) + 1)):
        chosen = s["options"][int(name) - 1]
        return dict(s, phase="confirm", at=chosen), chosen.replace("T", " ") + " IST\n" + w[4]
    if s.get("phase") == "confirm" and name == "YES":
        try:
            v = db.change(c, owner, s["action"], s.get("at"), s["ref"], "WhatsApp", s["previous"])
            return clean, ((w[5] + "\n" + describe(v)) if v else w[8]) + "\n" + w[9]
        except Problem:
            return clean, w[10] + (" " + w[11] if old and old["at"] == s["previous"] else "")
    return s, w[9] + "\n" + ("LANG · " + MENU)


def reply(db, owner, sid, msg):
    with db.transaction() as c:
        cache = c.execute(
            "SELECT reply FROM replies WHERE site=? AND owner=? AND sid=?", (db.site, owner, sid)
        ).fetchone()
        if cache:
            return cache[0]
        row = c.execute(
            "SELECT state FROM chats WHERE site=? AND owner=? AND stamp>?",
            (db.site, owner, (now() - timedelta(minutes=15)).isoformat()),
        ).fetchone()
        state, output = step(db, c, owner, msg, json.loads(row[0]) if row else {})
        stamp = now().isoformat()
        c.execute("DELETE FROM chats WHERE stamp<?", ((now() - timedelta(minutes=15)).isoformat(),))
        c.execute(
            "INSERT OR REPLACE INTO chats VALUES (?,?,?,?)",
            (db.site, owner, json.dumps(state), stamp),
        )
        c.execute("INSERT INTO replies VALUES (?,?,?,?,?)", (db.site, owner, sid, output, stamp))
        c.execute("DELETE FROM replies WHERE stamp<?", ((now() - timedelta(days=2)).isoformat(),))
        return output
