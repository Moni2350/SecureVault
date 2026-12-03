"""
encryption_service.py
Encrypts and decrypts document files using Fernet (symmetric encryption,
AES-128 under the hood, with built-in tamper detection).

Key concept: this is DIFFERENT from password hashing. Passwords are hashed
(one-way — you never need the original back). Documents are encrypted
(two-way — you must be able to recover the exact original file).
"""

import os
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()
KEY_FILE = "secret.key"


def load_or_create_key():
    """
    Loads the encryption key from secret.key, or creates one if it doesn't
    exist yet. This runs once when the app starts.
    """
    env_key = os.getenv("ENCRYPTION_KEY")
    if env_key:
        return env_key.encode()
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            return f.read()
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
        return key


_key = load_or_create_key()
_fernet = Fernet(_key)


def encrypt_file(file_bytes):
    """Takes raw file bytes, returns encrypted bytes."""
    return _fernet.encrypt(file_bytes)


def decrypt_file(encrypted_bytes):
    """Takes encrypted bytes, returns the original raw file bytes."""
    return _fernet.decrypt(encrypted_bytes)