import json
import os
import requests
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")


def load_config():
    with open("config.json") as f:
        return json.load(f)


def find_reply(comment_text):
    config = load_config()
    text_lower = comment_text.lower()
    for keyword, reply in config["keywords"].items():
        if keyword.lower() in text_lower:
            return reply
    return config.get("default_reply")


def post_reply(comment_id, message):
    url = f"https://graph.facebook.com/v19.0/{comment_id}/replies"
    response = requests.post(url, data={
        "message": message,
        "access_token": ACCESS_TOKEN,
    })
    result = response.json()
    if "error" in result:
        print(f"[ERROR] Failed to reply: {result['error']}")
    else:
        print(f"[OK] Replied to comment {comment_id}")
    return result


# --- Webhook verification (Meta sends a GET to confirm the URL) ---
@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("[OK] Webhook verified")
        return challenge, 200
    print("[ERROR] Webhook verification failed")
    return "Forbidden", 403


# --- Receive new comments from Meta ---
@app.route("/webhook", methods=["POST"])
def handle_webhook():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"status": "no data"}), 400

    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "comments":
                continue

            value = change.get("value", {})
            comment_id = value.get("id")
            comment_text = value.get("text", "")
            from_user = value.get("from", {}).get("username", "unknown")

            print(f"[COMMENT] @{from_user}: {comment_text}")

            reply = find_reply(comment_text)
            if reply and comment_id:
                post_reply(comment_id, reply)

    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"Bot running on port {port} ...")
    app.run(host="0.0.0.0", port=port)
