import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def log_auth_attempt(user_id, step, status, ip_address):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO auth_logs (user_id, step, status, ip_address) "
        "VALUES (%s, %s, %s, %s)",
        (user_id, step, status, ip_address),
    )
    conn.commit()
    cursor.close()
    conn.close()


def save_face_encoding(user_id, encoding_bytes):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET face_encoding = %s WHERE id = %s",
        (encoding_bytes, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()


def get_face_encoding(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT face_encoding FROM users WHERE id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row["face_encoding"] if row else None

def save_totp_secret(user_id, secret):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET totp_secret = %s WHERE id = %s",
        (secret, user_id),
    )
    conn.commit()
    cursor.close()
    conn.close()


def get_totp_secret(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT totp_secret FROM users WHERE id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row["totp_secret"] if row else None

def save_document(user_id, original_filename, encrypted_path, file_type):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO documents (user_id, original_filename, encrypted_path, file_type) "
        "VALUES (%s, %s, %s, %s)",
        (user_id, original_filename, encrypted_path, file_type),
    )
    conn.commit()
    cursor.close()
    conn.close()


def get_documents_for_user(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM documents WHERE user_id = %s ORDER BY uploaded_at DESC",
        (user_id,),
    )
    docs = cursor.fetchall()
    cursor.close()
    conn.close()
    return docs


def get_document_by_id(doc_id, user_id):
    """user_id check here matters -- prevents user A from downloading user B's document by guessing an ID."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM documents WHERE id = %s AND user_id = %s",
        (doc_id, user_id),
    )
    doc = cursor.fetchone()
    cursor.close()
    conn.close()
    return doc