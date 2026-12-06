from flask import Flask, jsonify
import json
import os

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({"owner": "อารัญ คหาปนะ", "system": "ARUN ระบบจริง", "status": "OK"})

@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "arun-real-system"})

@app.route("/orders")
def orders():
    path = "arun-db-real.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return jsonify(data)
    return jsonify({"orders": []})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
