import os
import requests
from flask import Flask, request
import anthropic

app = Flask(__name__)

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]
WA_TOKEN = os.environ["WA_TOKEN"]
WA_PHONE_ID = os.environ["WA_PHONE_ID"]
PAGE_TOKEN = os.environ.get("PAGE_TOKEN", "")

client = anthropic.Anthropic()

SYSTEM = (
    "أنت مساعد يرد على رسائل العملاء نيابة عن ياسر. "
    "رد بالعربية بلهجة ودودة ومختصرة. "
    "إذا لم تعرف الجواب قل إن ياسر سيرد عليهم قريباً."
)

def ask_claude(text):
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=400,
        system=SYSTEM,
        messages=[{"role": "user", "content": text}],
    )
    return msg.content[0].text

def send_whatsapp(to, text):
    url = f"https://graph.facebook.com/v21.0/{WA_PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WA_TOKEN}"}
    body = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    requests.post(url, headers=headers, json=body, timeout=20)

def send_messenger(psid, text):
    url = "https://graph.facebook.com/v21.0/me/messages"
    params = {"access_token": PAGE_TOKEN}
    body = {"recipient": {"id": psid}, "message": {"text": text}}
    requests.post(url, params=params, json=body, timeout=20)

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
                            reply = ask_claude(m["text"]["body"])
                            send_whatsapp(m["from"], reply)
        elif data.get("object") == "page":
            for entry in data["entry"]:
                for ev in entry.get("messaging", []):
                    msg = ev.get("message", {})
                    if "text" in msg and not msg.get("is_echo"):
                        reply = ask_claude(msg["text"])
                        send_messenger(ev["sender"]["id"], reply)
    except Exception as e:
        print("error:", e)
    return "ok", 200

@app.route("/")
def home():
    return "bot is running"
