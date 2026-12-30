import os
import requests
from flask import Flask, request

app = Flask(__name__)

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]
WA_TOKEN = os.environ["WA_TOKEN"]
WA_PHONE_ID = os.environ["WA_PHONE_ID"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
PAGE_TOKEN = os.environ.get("PAGE_TOKEN", "")

MODEL = "gemini-3.5-flash-lite"
GRAPH = "https://graph.facebook.com/v21.0"

SYSTEM = (
    "أنت مساعد يرد على زبائن مكتب ليان للدعاية والإعلان. "
    "رد بالعربية باختصار وود. "
    "لا تخترع أسعاراً أو مواعيد، وإذا لم تعرف قل إن ياسر سيرد قريباً."
)

def ask_ai(text):
    fallback = "وصلتنا رسالتك، وسنرد عليك قريباً."
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + MODEL + ":generateContent",
            headers={"x-goog-api-key": GEMINI_KEY},
            json={
                "system_instruction": {"parts": [{"text": SYSTEM}]},
                "contents": [{"role": "user", "parts": [{"text": text}]}],
            },
            timeout=25,
        )
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts) or fallback
    except Exception as e:
        print("gemini error:", e)
        return fallback

def send_whatsapp(to, text):
    r = requests.post(
        f"{GRAPH}/{WA_PHONE_ID}/messages",
        headers={"Authorization": f"Bearer {WA_TOKEN}"},
        json={"messaging_product": "whatsapp", "to": to,
              "type": "text", "text": {"body": text}},
        timeout=20,
    )
    print("whatsapp:", r.status_code, r.text)

def send_messenger(psid, text):
    r = requests.post(
        f"{GRAPH}/me/messages",
        params={"access_token": PAGE_TOKEN},
        json={"recipient": {"id": psid}, "message": {"text": text}},
        timeout=20,
    )
    print("messenger:", r.status_code)

@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge", ""), 200
    return "forbidden", 403

@app.route("/webhook", methods=["POST"])
def incoming():
    data = request.get_json(silent=True) or {}
    try:
        if data.get("object") == "whatsapp_business_account":
            for entry in data["entry"]:
                for change in entry["changes"]:
                    for m in change["value"].get("messages", []):
                        if m.get("type") == "text":
                            send_whatsapp(m["from"], ask_ai(m["text"]["body"]))
        elif data.get("object") == "page":
            for entry in data["entry"]:
                for ev in entry.get("messaging", []):
                    msg = ev.get("message", {})
                    if "text" in msg and not msg.get("is_echo"):
                        send_messenger(ev["sender"]["id"], ask_ai(msg["text"]))
    except Exception as e:
        print("error:", e)
    return "ok", 200

@app.route("/")
def home():
    return "bot is running"
