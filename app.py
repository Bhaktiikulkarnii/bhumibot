from flask import Flask, render_template, request, jsonify
from deep_translator import GoogleTranslator
from langdetect import detect
from fuzzywuzzy import process
import re
import json
import os

app = Flask(__name__)

# ================== MACHINE DATA ==================
machine_data = {
    "name": "Automatic Transplanter",
    "cycle_time_sec": 2,
    "plant_spacing_mm": 300,
    "wheel_diameter_mm": 310,
    "wheel_circumference_mm": 973,
    "encoder_ppr": 600,
    "pulses_per_plant": 185,
    "machine_speed_mps": 0.15,
    "accuracy_mm": 10,
    "success_rate": 95
}

# ================== HARDWARE ==================
hardware = {
    "motors": {
        "conveyor": "NEMA 23",
        "arm": "NEMA 23",
        "digging": "NEMA 34",
        "gripper": "MG995 Servo"
    },
    "driver": "TB6600",
    "controller": "ESP32 / Arduino",
    "sensors": {
        "encoder": "600 PPR rotary encoder",
        "proximity": "RM30 inductive",
        "ir": "E18-D80NK"
    }
}

# ================== PROCESS ==================
process_flow = [
    "Encoder detects distance",
    "Trigger planting",
    "Start digging motor",
    "Pick sapling",
    "Move arm down",
    "Place sapling",
    "Return arm",
    "Stop digging"
]

# ================== SAPLING DATA ==================
sapling_data = {
    "tomato": {"depth": "4–6 cm", "spacing": "45–60 cm"},
    "brinjal": {"depth": "5–7 cm", "spacing": "45–60 cm"},
    "chilli": {"depth": "4–5 cm", "spacing": "45 cm"}
}
data = {
    "systems":[
        {"name":"Pick-up System","description":"Responsible for picking saplings."},
        {"name":"Conveying System","description":"Moves saplings."},
        {"name":"Planting System","description":"Places saplings."}
    ],
    "team":{"name":"BHUMIPUTRA","college":"Deogiri College of Engineering and Management Studies"}
}

# ================== FAULT DB ==================
fault_db = {
    "plants missing": {
        "causes": ["No sapling", "Timing mismatch", "Sensor failure"],
        "solutions": ["Check tray", "Fix timing", "Check sensors"]
    },
    "motor vibration": {
        "causes": ["Low current", "Wrong microstepping", "Mechanical load"],
        "solutions": ["Increase current", "Check driver", "Inspect mechanics"]
    }
}

# ================== UTILS ==================
def normalize(text):
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s\u0900-\u097F]", "", text)
    return re.sub(r"\s+", " ", text).strip()

def translate(text, target_lang):
    if target_lang not in ["en", "hi", "mr"]:
        target_lang = "en"
    if target_lang == "en":
        return text
    return GoogleTranslator(source='en', target=target_lang).translate(text)

# ================== MULTILINGUAL KEYWORDS ==================
keyword_map = {
    "hello": ["hello","hii","hey","namaste","हाय","हैलो","हॅलो","हॅलो!","नमस्ते"],
    "good morning": ["good morning","सुबह","सुप्रभात","शुभ प्रभात"],
    "good evening": ["good evening","शाम","शुभ संध्या"],
    "good night": ["good night","शुभ रात्र","शुभ रात्री"],
    "ok": ["ok","okay","ठीक","ठीक है","ठीक आहे"],
    "yes": ["yes","हाँ","होय"],
    "no": ["no","नहीं","नाही"],
    "nice": ["nice","चांगले","सुंदर","छान"],
    "great": ["great","सुपर","उत्कृष्ट","छान"],
    "kind": ["kind","मिठास","दयाळू"],
    "machine name": ["machine name","name of machine","मशीन","यंत्र","मशीनचे नाव","ट्रांसप्लांटर","transplanter"],
    "digging cycle time": ["digging cycle","cycle time","digging time","खोदण्याची वेळ","खोदण्याचा चक्रकाल","digging motor cycle"],
    "machine weight": ["weight","machine weight","वजन","यंत्र वजन"],
    "machine dimensions": ["dimensions","size","machine dimensions","आकार","यंत्राचा आकार"],
    "working width": ["working width","planting width","कामाचा रुंदी","रोपणी रुंदी"],
    "planting capacity per hour": ["capacity","plants per hour","hourly planting","प्रति तास रोपांची क्षमता"],
    "wheel diameter": ["wheel diameter","diameter","व्हील व्यास","चाकाचा व्यास"],
    "wheel circumference": ["wheel circumference","circumference","चाकाचा परिघ","परिघ"],
    "encoder pulses per plant": ["encoder pulses","pulses per plant","पल्स प्रति पिक","एन्कोडर पल्स"],
    "machine speed": ["speed","machine speed","गती","वेग"],
    "recommended speed": ["recommended speed","optimal speed","शिफारस केलेला वेग","शिफारस केलेली गती"],
    "plant spacing": ["plant spacing","spacing","distance","अंतर","पिक अंतर","रोपांचे अंतर"],
    "success rate": ["success rate","efficiency","यशाचा दर","यशाची टक्केवारी"],
    "planting accuracy": ["accuracy","precision","रोपणी अचूकता","अचूकता"],
    "motors used": ["motors","motor","मोटर","मोटर्स","used motors","motors in machine"],
    "conveyor motor": ["conveyor motor","कॉन्व्हेयर मोटर"],
    "arm motor": ["arm motor","हात मोटर","आर्म मोटर"],
    "digging motor": ["digging motor","खोदण्याची मोटर","dig motor"],
    "gripper motor": ["gripper motor","gripper servo","ग्रिपर मोटर"],
    "motor driver": ["motor driver","driver","मोटर ड्रायव्हर","ड्रायव्हर"],
    "controller": ["controller","esp32","arduino","कंट्रोलर"],
    "sensors used": ["sensors","sensor","सेन्सर","सेंसर","used sensors","sensors in machine"],
    "encoder": ["encoder","एन्कोडर","encoder sensor"],
    "proximity sensor": ["proximity sensor","प्रॉक्सिमिटी सेंसर","आरएम३०","RM30"],
    "ir sensor": ["ir sensor","infrared sensor","इन्फ्रारेड सेंसर","E18-D80NK"],
    "planting process": ["process","workflow","planting process","रोपणी प्रक्रिया","कामाची प्रक्रिया"],
    "planting trigger": ["trigger","planting trigger","start planting","ट्रिगर"],
    "tomato planting": ["tomato","टमाटर","tomato planting","tomato depth","टमाटर रोपणी"],
    "brinjal planting": ["brinjal","बैंगन","brinjal planting","बैंगन रोपणी"],
    "chilli planting": ["chilli","मिरची","chilli planting","मिरची रोपणी"],
    "crops": ["crops","plants","पिक","फळफुल"],
    "plants missing fault": ["plants missing","missing plants","पिक गायब","पिक नाही"],
    "motor vibration fault": ["motor vibration","vibration","मोटर कंप","कंप"],
    "soil recommendation": ["soil","soil type","माती","recommended soil"],
    "recommended sapling tray": ["tray","sapling tray","पोधा ट्रे","sapling tray recommendation"],
    "max slope operation": ["slope","incline","max slope","maximum slope","सर्वोच्च उतार","सर्वोच्च ढलान"],
    "rows planted simultaneously": ["rows","rows per cycle","रोपांची रेषा","simultaneous rows"],
    "calibrate encoder": ["calibrate encoder","encoder calibration","एन्कोडर कॅलिब्रेट","कॅलिब्रेशन"],
    "adjust planting depth": ["adjust depth","planting depth","set depth","गहराई समायोजित करा","रोपणी खोलवट"],
    "maintain motors": ["maintain motors","motor maintenance","मोटर देखभाल"],
    "troubleshoot sensors": ["sensor troubleshooting","check sensors","सेन्सर तपासा","सेंसर तपासणी"],
    "plant other crops": ["other crops","plant different crops","इतर पिके रोपा"],
    "check alignment": ["alignment","machine alignment","यंत्राची सरळ रेषा तपासा"],
    "store machine": ["store","storage","machine storage","यंत्र साठवणे"],
    "change spacing": ["change spacing","adjust spacing","spacing adjustment","अंतर बदलणे","पिक अंतर समायोजित करा"],
    "reset learning": ["reset learning","forget knowledge","भूल जाऊ द्या","शिकण्याची रीसेट"],
    "update firmware": ["update firmware","flash code","फर्मवेअर अपडेट करा"],
    "contact service": ["contact service","support","सपोर्ट संपर्क","सेवा संपर्क"],
    "can learn new answers": ["learn","learn new","can remember","स्मरण","शिका","मी शिकू शकतो"],
    "improve accuracy": ["improve accuracy","better precision","अचूकता सुधारणा","अचूकता सुधारवा"]
}
# ================== DYNAMIC KB ==================
KB_FILE = "knowledge_base.json"

def build_knowledge_base():
    kb = {}
    # Machine data
    kb["machine name"] = f"🚜 Machine: {machine_data['name']}\nCycle: {machine_data['cycle_time_sec']} sec"
    kb["spacing"] = f"🌱 Plant Spacing: {machine_data['plant_spacing_mm']} mm"
    kb["speed"] = f"⚡ Speed: {machine_data['machine_speed_mps']} m/s"
    kb["motors"] = f"🔩 Motors: {hardware['motors']}"
    kb["sensors"] = f"📡 Sensors: {hardware['sensors']}"
    kb["process"] = "⚙️ Working Process:\n" + "\n".join(process_flow)
    # Saplings
    for crop, info in sapling_data.items():
        kb[crop] = f"{crop.capitalize()}\nDepth: {info['depth']}\nSpacing: {info['spacing']}"
    # Faults
    for fault, info in fault_db.items():
        kb[fault] = f"{fault.capitalize()}\nCauses: {', '.join(info['causes'])}\nSolutions: {', '.join(info['solutions'])}"
    # Greetings
    kb["hello"] = "👋 Hello! How can I help you today?"
    kb["hi"] = "👋 Hi there! Need info about the machine?"
    kb["ok"] = "👍 Okay!"
    kb["yes"] = "✅ Great!"
    kb["nice"] = "😊 Thanks!"
    kb["great"] = "🎉 Awesome!"
    # Load dynamic KB
    if os.path.exists(KB_FILE):
        with open(KB_FILE, "r", encoding="utf-8") as f:
            dynamic_kb = json.load(f)
            kb.update(dynamic_kb)
    return kb

knowledge_base = build_knowledge_base()

def save_dynamic_kb(question, answer):
    dynamic_kb = {}
    if os.path.exists(KB_FILE):
        with open(KB_FILE, "r", encoding="utf-8") as f:
            dynamic_kb = json.load(f)
    dynamic_kb[question] = answer
    with open(KB_FILE, "w", encoding="utf-8") as f:
        json.dump(dynamic_kb, f, ensure_ascii=False, indent=2)

# ================== ANSWER FUNCTION ==================
pending_answers = {}

def get_answer(user_msg, session_id=None):
    # Detect language
    try:
        lang = detect(user_msg)
        if lang not in ["en","hi","mr"]:
            lang = "en"
    except:
        lang = "en"

    nq = normalize(user_msg)

    # Check if user is replying to pending question
    if session_id in pending_answers:
        original_q = pending_answers.pop(session_id)
        save_dynamic_kb(original_q, user_msg)
        global knowledge_base
        knowledge_base = build_knowledge_base()
        return translate("✅ Got it! I will remember this for next time.", lang)

    # First, try keyword map fuzzy match
    matched_key = None
    for key, synonyms in keyword_map.items():
        match, score = process.extractOne(nq, synonyms)
        if score >= 70:
            matched_key = key
            break

    # If no keyword match, try KB keys directly
    if not matched_key:
        match, score = process.extractOne(nq, knowledge_base.keys())
        if score >= 60:
            matched_key = match

    if matched_key and matched_key in knowledge_base:
        ans = knowledge_base[matched_key]
        return translate(ans, lang)
    else:
        # Save as pending question for learning
        if session_id:
            pending_answers[session_id] = nq
        return translate("🤖 I don't know the answer. Can you please provide it?", lang)

# ================== ROUTES ==================
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/get", methods=["POST"])
def chat():
    user_msg = request.json["msg"]
    session_id = request.json.get("session_id","default")
    try:
        reply = get_answer(user_msg, session_id)
    except Exception as e:
        print("ERROR:", e)
        reply = "⚠️ Error occurred"
    return jsonify({"response": reply})

# ================== RUN ==================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)