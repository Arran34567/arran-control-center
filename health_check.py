from flask import Blueprint, jsonify

health_check = Blueprint("health_check", __name__)

@health_check.route("/health")
def health():
    return jsonify({"status": "ok", "service": "arran-control-center"})
