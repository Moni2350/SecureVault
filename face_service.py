"""
face_service.py
Handles converting webcam images into face encodings, and comparing them.

Key concept: we never store or compare raw images. We store a 128-number
"fingerprint" of the face geometry, and compare fingerprints using distance.
"""

import base64
import io
import pickle
import numpy as np
from PIL import Image
import face_recognition


def decode_base64_image(base64_string):
    """Converts a data:image/jpeg;base64,... string from the browser into a numpy array."""
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]
    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return np.array(image)


def get_face_encoding(base64_image):
    """
    Returns a 128-dimension face encoding (numpy array), or None if no face
    was detected in the image. Only handles the first face found.
    """
    image_array = decode_base64_image(base64_image)
    encodings = face_recognition.face_encodings(image_array)
    if len(encodings) == 0:
        return None
    return encodings[0]


def encoding_to_bytes(encoding):
    """Serializes a numpy encoding so it can be stored in a MySQL BLOB column."""
    return pickle.dumps(encoding)


def bytes_to_encoding(data):
    """Deserializes a BLOB back into a numpy encoding."""
    return pickle.loads(data)


def compare_faces(known_encoding, new_encoding, tolerance=0.6):
    """
    Returns (is_match: bool, distance: float).
    Lower distance = more similar. 0.6 is the standard threshold used by
    the face_recognition library — below it is considered the same person.
    """
    distance = face_recognition.face_distance([known_encoding], new_encoding)[0]
    return distance <= tolerance, distance