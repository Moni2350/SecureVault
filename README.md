# Secure Vault
Flask app: password + face recognition + liveness + TOTP, with encrypted document storage.

## Run locally
    pip install -r requirements.txt
    cp .env.example .env      # fill in values
    # download shape_predictor_68_face_landmarks.dat from dlib.net and place it in this folder
    python app.py

Generate keys:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # ENCRYPTION_KEY
    python -c "import secrets; print(secrets.token_hex(32))"                                    # FLASK_SECRET_KEY

Create tables by running `schema.sql` on your MySQL database.
