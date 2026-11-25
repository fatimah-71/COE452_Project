
from flask import Flask, request, jsonify, send_file
from io import BytesIO
from PIL import UnidentifiedImageError

from image_compression import compress_image

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "worker": "healthy",
        "status": "available"
    }), 200


@app.route("/compress", methods=["POST"])
def compress():
    uploaded_file = request.files.get("image")

    if not uploaded_file:
        return jsonify({"error": "No image uploaded"}), 400

    try:
        image_bytes = uploaded_file.read()

        compressed_bytes, note = compress_image(image_bytes)

        response = send_file(
            BytesIO(compressed_bytes),
            mimetype="image/jpeg",
            as_attachment=True,
            download_name="compressed.jpg"
        )

        if note:
            response.headers["X-Compression-Note"] = note

        return response

    except (UnidentifiedImageError, OSError, ValueError):
        return jsonify({"error": "Invalid image"}), 400
