from flask import Flask, request, render_template, send_file, abort
import os
import uuid
import qrcode
import threading

app = Flask(__name__)

# ---------------- CONFIG ----------------
UPLOAD_FOLDER = "uploads"
QR_FOLDER = "static/qr"
MAX_SIZE = 1 * 1024 * 1024   # 1 MB
DELETE_AFTER = 300           # 5 minutes
# ----------------------------------------

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(QR_FOLDER, exist_ok=True)

# Maps internal file id -> original filename
file_map = {}


def auto_delete(file_path, qr_path, internal_id):
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
        if os.path.exists(qr_path):
            os.remove(qr_path)
        file_map.pop(internal_id, None)
        print("Auto-deleted:", internal_id)
    except Exception as e:
        print("Delete error:", e)


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        file = request.files.get("file")

        if not file:
            return "No file uploaded", 400

        # Check file size
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)

        if size > MAX_SIZE:
            return "File too large (Max 1MB)", 400

        # Generate internal ID
        internal_id = str(uuid.uuid4())
        original_name = file.filename

        # Save file
        file_path = os.path.join(UPLOAD_FOLDER, internal_id)
        file.save(file_path)

        # Store filename mapping
        file_map[internal_id] = original_name

        # Generate download URL
        download_url = request.host_url + "download/" + internal_id

        # Generate QR
        qr_path = os.path.join(QR_FOLDER, f"{internal_id}.png")
        qr = qrcode.make(download_url)
        qr.save(qr_path)

        # Start auto-delete timer
        threading.Timer(
            DELETE_AFTER,
            auto_delete,
            args=[file_path, qr_path, internal_id]
        ).start()

        return render_template(
            "index.html",
            qr_image=qr_path,
            download_url=download_url
        )

    return render_template("index.html")


@app.route("/download/<internal_id>")
def download(internal_id):
    file_path = os.path.join(UPLOAD_FOLDER, internal_id)

    if not os.path.exists(file_path):
        abort(404, "File expired or deleted")

    original_name = file_map.get(internal_id, "downloaded_file")

    return send_file(
        file_path,
        as_attachment=True,
        download_name=original_name
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
