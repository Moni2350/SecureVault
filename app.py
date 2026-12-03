import os
import bcrypt
from flask import Flask, render_template, request, redirect, url_for, session, flash
from db import get_connection, log_auth_attempt, save_face_encoding, get_face_encoding
from face_service import get_face_encoding as extract_face_encoding, encoding_to_bytes, bytes_to_encoding, compare_faces
from liveness_service import detect_blink_in_sequence
from services.otp_service import generate_totp_secret, generate_qr_code, verify_totp_code
from db import save_totp_secret, get_totp_secret
from dotenv import load_dotenv
import uuid
from flask import send_file
from encryption_service import encrypt_file, decrypt_file
from db import save_document, get_documents_for_user, get_document_by_id
import io

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024   # allow up to 16 MB per request
app.config["MAX_FORM_MEMORY_SIZE"] = 16 * 1024 * 1024 # raise the per-field limit too)

UPLOAD_FOLDER = "encrypted_uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/upload", methods=["POST"])
def upload():
    if "user_id" not in session:
        return redirect(url_for("login"))

    uploaded_file = request.files.get("document")
    if not uploaded_file or uploaded_file.filename == "":
        flash("Please choose a file to upload.", "error")
        return redirect(url_for("dashboard"))

    original_filename = uploaded_file.filename
    file_bytes = uploaded_file.read()

    encrypted_bytes = encrypt_file(file_bytes)

    # Random filename on disk -- never trust/reuse the original filename directly,
    # since it can contain unsafe characters or collide with existing files.
    stored_filename = f"{uuid.uuid4().hex}.enc"
    stored_path = os.path.join(UPLOAD_FOLDER, stored_filename)

    with open(stored_path, "wb") as f:
        f.write(encrypted_bytes)

    file_type = original_filename.rsplit(".", 1)[-1] if "." in original_filename else "unknown"
    save_document(session["user_id"], original_filename, stored_path, file_type)

    flash("Document uploaded and encrypted successfully.", "success")
    return redirect(url_for("dashboard"))


@app.route("/download/<int:doc_id>")
def download(doc_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    doc = get_document_by_id(doc_id, session["user_id"])
    if not doc:
        flash("Document not found.", "error")
        return redirect(url_for("dashboard"))

    with open(doc["encrypted_path"], "rb") as f:
        encrypted_bytes = f.read()

    decrypted_bytes = decrypt_file(encrypted_bytes)

    return send_file(
        io.BytesIO(decrypted_bytes),
        download_name=doc["original_filename"],
        as_attachment=True,
    )

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        face_image = request.form.get("face_image")

        if not face_image:
            flash("Please capture your face before signing up.", "error")
            return render_template("signup.html")

        face_encoding = extract_face_encoding(face_image)
        if face_encoding is None:
            flash("No face detected in the image. Try again with better lighting.", "error")
            return render_template("signup.html")

        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
        totp_secret = generate_totp_secret()

        conn = get_connection()
        cursor = conn.cursor(buffered=True)
        try:
            cursor.execute(
                "INSERT INTO users (username, email, password_hash, face_encoding, totp_secret) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, email, password_hash.decode("utf-8"),
                 encoding_to_bytes(face_encoding), totp_secret),
            )
            conn.commit()

            qr_code_image = generate_qr_code(totp_secret, username)
            return render_template("show_qr.html", qr_code_image=qr_code_image, secret=totp_secret)

        except Exception as e:
            flash(f"Signup failed: {e}", "error")
        finally:
            cursor.close()
            conn.close()

    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True, buffered=True)
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            # Password passed, but NOT fully logged in yet.
            # Store a "pending" identity and move to the face-scan step.
            session["pending_user_id"] = user["id"]
            session["pending_username"] = user["username"]

            log_auth_attempt(user["id"], "password", "success", request.remote_addr)
            return redirect(url_for("face_scan"))
        else:
            user_id = user["id"] if user else None
            log_auth_attempt(user_id, "password", "failure", request.remote_addr)
            flash("Invalid username or password.", "error")

    return render_template("login.html")

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form["email"].strip()

        conn = get_connection()
        cursor = conn.cursor(dictionary=True, buffered=True)

        try:
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user:
                session["reset_user_id"] = user["id"]
                return redirect(url_for("reset_password"))
            else:
                flash("Email not found", "error")

        except Exception as e:
            flash(f"Error: {e}", "error")

        finally:
            cursor.close()
            conn.close()

    return render_template("forgot_password.html")

@app.route("/face-scan", methods=["GET", "POST"])
def face_scan():
    if "pending_user_id" not in session:
        return redirect(url_for("login"))

    pending_user_id = session["pending_user_id"]

    if request.method == "POST":
        face_image = request.form.get("face_image")
        new_encoding = extract_face_encoding(face_image) if face_image else None

        if new_encoding is None:
            flash("No face detected. Try again.", "error")
            return render_template("face_scan.html")

        stored_encoding_bytes = get_face_encoding(pending_user_id)
        stored_encoding = bytes_to_encoding(stored_encoding_bytes)

        is_match, distance = compare_faces(stored_encoding, new_encoding)

        if is_match:
            log_auth_attempt(pending_user_id, "face", "success", request.remote_addr)
            return redirect(url_for("liveness_check"))
        else:
            log_auth_attempt(pending_user_id, "face", "failure", request.remote_addr)
            flash(f"Face did not match (distance: {distance:.2f}). Try again.", "error")

    return render_template("face_scan.html")


@app.route("/liveness-check", methods=["GET", "POST"])
def liveness_check():
    if "pending_user_id" not in session:
        return redirect(url_for("login"))

    pending_user_id = session["pending_user_id"]

    if request.method == "POST":
        frames_raw = request.form.get("frames")  # JSON string of base64 frames
        import json
        frames = json.loads(frames_raw) if frames_raw else []

        if detect_blink_in_sequence(frames):
            log_auth_attempt(pending_user_id, "liveness", "success", request.remote_addr)
            return redirect(url_for("verify_otp"))
        else:
            log_auth_attempt(pending_user_id, "liveness", "failure", request.remote_addr)
            flash("No blink detected. Please blink naturally and try again.", "error")
    return render_template("liveness_check.html")

@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    if "pending_user_id" not in session:
        return redirect(url_for("login"))

    pending_user_id = session["pending_user_id"]

    if request.method == "POST":
        entered_code = request.form["otp_code"].strip()
        secret = get_totp_secret(pending_user_id)

        if verify_totp_code(secret, entered_code):
            # Final layer passed. Fully log the user in.
            session["user_id"] = pending_user_id
            session["username"] = session.pop("pending_username")
            session.pop("pending_user_id")

            log_auth_attempt(pending_user_id, "otp", "success", request.remote_addr)
            return redirect(url_for("dashboard"))
        else:
            log_auth_attempt(pending_user_id, "otp", "failure", request.remote_addr)
            flash("Invalid or expired code. Try again.", "error")

    return render_template("verify_otp.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    documents = get_documents_for_user(session["user_id"])
    return render_template("dashboard.html", username=session["username"], documents=documents)

@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():

    if "reset_user_id" not in session:
        return redirect(url_for("forgot_password"))

    if request.method == "POST":

        password = request.form["password"]

        password_hash = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        conn = get_connection()
        cursor = conn.cursor(buffered=True)

        cursor.execute(
            "UPDATE users SET password_hash=%s WHERE id=%s",
            (password_hash, session["reset_user_id"])
        )

        conn.commit()

        cursor.close()
        conn.close()

        session.pop("reset_user_id")

        flash("Password updated successfully", "success")

        return redirect(url_for("login"))

    return render_template("reset_password.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)),
            debug=os.getenv("FLASK_DEBUG") == "1")