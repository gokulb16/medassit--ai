"""Local escalation prompts, independent of network services. No diagnosis."""
import re
import unicodedata

ALERT = {
    "en-IN": "Possible emergency. Alert clinic staff immediately or call 112 in India. Do not wait for a token.",
    "ta-IN": "அவசர நிலையாக இருக்கலாம். உடனே மருத்துவப் பணியாளரிடம் தெரிவிக்கவும் அல்லது இந்தியாவில் 112 ஐ அழைக்கவும். டோக்கனுக்காகக் காத்திருக்க வேண்டாம்.",
    "hi-IN": "आपात स्थिति हो सकती है। तुरंत क्लिनिक के कर्मचारी को बताएं या भारत में 112 पर कॉल करें। टोकन का इंतज़ार न करें।",
    "te-IN": "అత్యవసర పరిస్థితి కావచ్చు. వెంటనే వైద్య సిబ్బందికి చెప్పండి లేదా భారతదేశంలో 112కు కాల్ చేయండి. టోకెన్ కోసం వేచి ఉండకండి.",
    "ml-IN": "അടിയന്തര സാഹചര്യമാകാം. ഉടൻ ആരോഗ്യപ്രവർത്തകരെ അറിയിക്കുക അല്ലെങ്കിൽ ഇന്ത്യയിൽ 112 വിളിക്കുക. ടോക്കണായി കാത്തിരിക്കരുത്.",
}

# Conservative mentions, including some negated or historical reports.
# These examples do not cover all emergencies, dialects or misspellings.
SIGNS = (
    "chest pain", "chest pressure", "chest tightness", "pain in my chest",
    "chest hurts", "pressure in my chest", "can't breathe", "cannot breathe",
    "can t breathe", "difficulty breathing", "trouble breathing", "shortness of breath",
    "struggling to breathe", "one sided weakness", "weakness on one side",
    "slurred speech", "face drooping", "heavy bleeding", "bleeding won't stop",
    "swollen lips", "throat swelling", "throat closing", "swollen throat",
    "unconscious", "unresponsive", "self harm", "suicide", "suicidal",
    "kill myself", "hurt myself", "want to die",
    "நெஞ்சு வலி", "நெஞ்சுவலி", "மார்பு வலி", "மூச்சு விட முடிய", "மூச்சுத்திணறல்",
    "nenju vali", "nenjuvali", "moochu vida mudiyala",
    "सीने में दर्द", "छाती में दर्द", "सांस नहीं आ", "साँस नहीं आ", "seene mein dard",
    "ఛాతి నొప్పి", "ఛాతిలో నొప్పి", "ఊపిరి ఆడటం లేదు",
    "നെഞ്ചുവേദന", "നെഞ്ച് വേദന", "ശ്വാസം മുട്ട",
)


def warning_sign(message):
    normalized = unicodedata.normalize("NFC", message).casefold().replace("’", "'")
    phrase = re.sub(r"[\s.,!?/\-–—]+", " ", normalized)
    return any(sign in phrase for sign in SIGNS)


def escalated(flag, brief):
    return bool(flag or brief.get("urgency_flag") == "EMERGENCY" or brief.get("red_flags"))


def valid_pin(value):
    return (isinstance(value, str) and value.isascii() and value.isdigit()
            and 8 <= len(value) <= 16 and len(set(value)) >= 3
            and value not in "01234567890123456789"
            and value not in "98765432109876543210")
