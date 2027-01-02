"""Question bank for the local browser walkthrough and guided clinic fallback."""
LANGS = ("en-IN", "ta-IN", "hi-IN", "te-IN", "ml-IN")
TOPICS = {
    "temperature": ("fever","temperature","காய்ச்சல்","காய்ச்ச","बुखार","बुख़ार","జ్వరం","പനി"),
    "cough": ("cough","இருமல்","खांसी","खाँसी","దగ్గు","ചുമ"),
    "pain": ("pain","ache","hurts","வலி","दर्द","నొప్పి","വേദന"),
    "skin": ("rash","itch","அரிப்பு","खुजली","దురద","ചൊറിച്ചിൽ"),
}
SPECIAL = {
    "temperature": ["Have you measured your temperature? If so, what was the reading?", "வெப்பநிலை அளந்தீர்களா? அளந்திருந்தால் எவ்வளவு?", "क्या आपने तापमान मापा है? यदि हाँ, कितना था?", "మీరు ఉష్ణోగ్రత కొలిచారా? ఎంత ఉంది?", "ചൂട് അളന്നിട്ടുണ്ടോ? എങ്കിൽ എത്രയായിരുന്നു?"],
    "cough": ["Is the cough dry or are you bringing up mucus?", "இருமல் வறட்டாக உள்ளதா அல்லது சளி வருகிறதா?", "खांसी सूखी है या बलगम आता है?", "పొడి దగ్గు ఉందా లేదా కఫం వస్తోందా?", "വരണ്ട ചുമയാണോ അതോ കഫം ഉണ്ടോ?"],
    "pain": ["Where do you feel the pain, and how would you describe it?", "எங்கு வலிக்கிறது? வலி எப்படி இருக்கிறது?", "दर्द कहाँ है और कैसा महसूस होता है?", "నొప్పి ఎక్కడ ఉంది, ఎలా అనిపిస్తోంది?", "എവിടെയാണ് വേദന? അത് എങ്ങനെ അനുഭവപ്പെടുന്നു?"],
    "skin": ["Where did the skin change start, and has it spread?", "தோல் மாற்றம் எங்கு தொடங்கியது? பரவியுள்ளதா?", "त्वचा में बदलाव कहाँ शुरू हुआ? क्या यह फैला है?", "చర్మంలో మార్పు ఎక్కడ మొదలైంది? వ్యాపించిందా?", "ചർമ്മത്തിലെ മാറ്റം എവിടെ തുടങ്ങി? അത് പടർന്നിട്ടുണ്ടോ?"],
}
INTRO = ["What problem would you like to tell the doctor about?", "உங்கள் உடல்நலப் பிரச்சனையை மருத்துவரிடம் சொல்லுங்கள்.", "आप डॉक्टर को किस समस्या के बारे में बताना चाहते हैं?", "మీ ఆరోగ్య సమస్య గురించి చెప్పండి.", "നിങ്ങളുടെ ആരോഗ്യ പ്രശ്നം വിവരിക്കാമോ?"]


def topic_for(text):
    return next((key for key, terms in TOPICS.items()
                 if any(word in text.casefold() for word in terms)), None)
