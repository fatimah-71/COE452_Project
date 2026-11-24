
from flask import Flask, request, jsonify, Response
import requests

from weighted_round_robin import select_worker_wrr

app = Flask(__name__)

WORKERS = {
    "worker1": "http://worker1:8080",
    "worker2": "http://worker2:8080",
    "worker3": "http://worker3:8080"
}


def get_healthy_workers():
    healthy = []

    for name, url in WORKERS.items():
        try:
            response = requests.get(
                f"{url}/health",
                timeout=2
            )

            if response.status_code == 200:
                healthy.append(name)

        except requests.RequestException:
            continue

    return healthy


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "gateway",
        "status": "healthy"
    }), 200


@app.route("/compress", methods=["POST"])
def compress():
    uploaded_file = request.files.get("image")

    if not uploaded_file:
        return jsonify({"error": "No image uploaded"}), 400

    healthy_workers = get_healthy_workers()

    selected_worker = select_worker_wrr(healthy_workers)

    if selected_worker is None:
        return jsonify({
            "error": "No available workers"
        }), 503

    try:
        image_bytes = uploaded_file.read()

        response = requests.post(
            f"{WORKERS[selected_worker]}/compress",
            files={
                "image": (
                    uploaded_file.filename,
                    image_bytes,
                    uploaded_file.mimetype
                )
            },
            timeout=60
        )

        result = Response(
            response.content,
            status=response.status_code,
            content_type=response.headers.get(
                "Content-Type",
                "application/octet-stream"
            )
        )

        result.headers["X-Worker-ID"] = selected_worker

        if "X-Compression-Note" in response.headers:
            result.headers["X-Compression-Note"] = (
                response.headers["X-Compression-Note"]
            )

        return result

    except requests.RequestException:
        return jsonify({
            "error": "Worker request failed"
        }), 502
