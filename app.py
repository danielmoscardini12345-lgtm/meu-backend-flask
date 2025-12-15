from flask import Flask, request, jsonify
from flask_cors import CORS
import json, os, time, secrets

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# Aponta para o arquivo de keys
KEYS_FILE = os.getenv("KEYS_FILE", "keys.json")

# ---------------------------
# UTILIDADES
# ---------------------------
def load_keys():
    if not os.path.exists(KEYS_FILE):
        return {}
    with open(KEYS_FILE, "r") as f:
        return json.load(f)

def save_keys(data):
    with open(KEYS_FILE, "w") as f:
        json.dump(data, f, indent=4)

def now():
    return int(time.time())

def parse_duration(value, unit):
    if unit == "s": return value
    if unit == "m": return value * 60
    if unit == "h": return value * 3600
    if unit == "d": return value * 86400
    if unit == "mo": return value * 2592000
    if unit == "y": return value * 31536000
    if unit == "permanent": return None
    return None

def unit_label(unit):
    return {
        "s": "seconds",
        "m": "minutes",
        "h": "hours",
        "d": "days",
        "mo": "months",
        "y": "years",
        "permanent": "permanent"
    }.get(unit, "unknown")

def generate_key(prefix, unit):
    rand = secrets.token_urlsafe(16)
    return f"{prefix}-{unit_label(unit)}-{rand}"

# ---------------------------
# GERAR KEYS
# ---------------------------
@app.route("/keys/generate", methods=["POST"])
def generate_keys():
    data = request.json

    prefix = data.get("prefix", "key")
    amount = int(data.get("amount", 1))
    value = int(data.get("value", 0))
    unit = data.get("unit", "permanent")

    keys_db = load_keys()
    created = []

    for _ in range(amount):
        key = generate_key(prefix, unit)
        while key in keys_db:
            key = generate_key(prefix, unit)

        keys_db[key] = {
            "key": key,
            "status": "active",
            "created_at": now(),
            "activated_at": None,
            "expires_at": None,
            "duration": f"{value}{unit}",
            "type": unit_label(unit),
            "value": value,
            "unit": unit
        }

        created.append(keys_db[key])

    save_keys(keys_db)
    return jsonify({"created": created})

# ---------------------------
# LISTAR TODAS AS KEYS
# ---------------------------
@app.route("/keys", methods=["GET"])
def list_keys():
    keys_db = load_keys()
    for k, v in keys_db.items():
        if v["expires_at"] and now() > v["expires_at"]:
            v["status"] = "inactive"
    save_keys(keys_db)
    return jsonify(keys_db)

# ---------------------------
# ATIVAR / DESATIVAR
# ---------------------------
@app.route("/keys/status", methods=["POST"])
def toggle_key():
    data = request.json
    key = data.get("key")
    status = data.get("status")

    keys_db = load_keys()
    if key not in keys_db:
        return jsonify({"error": "key not found"}), 404

    keys_db[key]["status"] = status
    save_keys(keys_db)
    return jsonify({"success": True, "key": keys_db[key]})

# ---------------------------
# EXCLUIR KEY
# ---------------------------
@app.route("/keys/delete", methods=["POST"])
def delete_key():
    data = request.json
    key = data.get("key")

    keys_db = load_keys()
    if key not in keys_db:
        return jsonify({"error": "key not found"}), 404

    del keys_db[key]
    save_keys(keys_db)
    return jsonify({"success": True})

# ---------------------------
# VALIDAR LOGIN
# ---------------------------
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    key = data.get("key")
    keys_db = load_keys()

    if key not in keys_db:
        return jsonify({"status": "invalid"}), 401

    info = keys_db[key]

    if info.get("activated_at") is None:
        info["activated_at"] = now()
        duration_seconds = parse_duration(info["value"], info["unit"])
        info["expires_at"] = None if duration_seconds is None else info["activated_at"] + duration_seconds
        save_keys(keys_db)

    if info["expires_at"] and now() > info["expires_at"]:
        save_keys(keys_db)
        return jsonify({"status": "expired"}), 403

    if info["status"] != "active":
        return jsonify({"status": "inactive"}), 403

    return jsonify({"status": "ok", "key_info": info})

# ---------------------------
# RODA O SERVIDOR
# ---------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)