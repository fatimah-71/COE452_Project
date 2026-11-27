
from flask import Flask, request, jsonify, Response
import requests
from resource_aware import select_worker_resource_aware, start_monitor

# Start the background resource monitor.
start_monitor(interval=5.0, csv_path="/tmp/resource_log.csv")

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

    image_bytes = uploaded_file.read()
    healthy_workers = get_healthy_workers()

    if not healthy_workers:
        return jsonify({"error": "No available workers"}), 503

    # Try each healthy worker at most once.
    workers_to_try = healthy_workers.copy()

    attempted = False

    while workers_to_try:
        selected_worker = select_worker_resource_aware(workers_to_try)

        if selected_worker is None:
            if not attempted:
                return jsonify({"error": "No eligible workers"}), 503
            break

        attempted = True
        workers_to_try.remove(selected_worker)

        try:
            worker_response = requests.post(
                f"{WORKERS[selected_worker]}/compress",
                files={
                    "image": (
                        uploaded_file.filename or "image",
                        image_bytes,
                        uploaded_file.mimetype or "application/octet-stream"
                    )
                },
                timeout=(3, 60)
            )

            # Retry another worker if this worker returns a server error.
            if worker_response.status_code >= 500:
                continue

            result = Response(
                worker_response.content,
                status=worker_response.status_code,
                content_type=worker_response.headers.get(
                    "Content-Type",
                    "application/octet-stream"
                )
            )

            result.headers["X-Worker-ID"] = selected_worker

            if "X-Compression-Note" in worker_response.headers:
                result.headers["X-Compression-Note"] = (
                    worker_response.headers["X-Compression-Note"]
                )

            if "Content-Disposition" in worker_response.headers:
                result.headers["Content-Disposition"] = (
                    worker_response.headers["Content-Disposition"]
                )

            return result

        except requests.RequestException:
            # Try the next available worker.
            continue

    return jsonify({
        "error": "All available workers failed"
    }), 502

