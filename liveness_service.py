"""
liveness_service.py
Detects a genuine blink across a sequence of frames using Eye Aspect Ratio (EAR).

Why this matters: face matching alone can be fooled by a printed photo or a
photo on a phone screen. A blink requires a real eyelid moving in real time,
which a static image can never produce.
"""

import base64
import io
import numpy as np
from PIL import Image
import dlib
from scipy.spatial import distance as dist

# Load once at import time (loading per-request would be slow)
detector = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor("shape_predictor_68_face_landmarks.dat")

# Landmark indices for the eyes (standard 68-point dlib model)
LEFT_EYE = list(range(42, 48))
RIGHT_EYE = list(range(36, 42))

EAR_THRESHOLD = 0.21       # below this = eye considered "closed"
CONSECUTIVE_FRAMES = 2      # how many low-EAR frames in a row count as a real blink


def decode_base64_image(base64_string):
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]
    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return np.array(image)


def eye_aspect_ratio(eye_points):
    """
    eye_points: 6 (x, y) coordinates around one eye.
    Formula: (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)
    """
    A = dist.euclidean(eye_points[1], eye_points[5])
    B = dist.euclidean(eye_points[2], eye_points[4])
    C = dist.euclidean(eye_points[0], eye_points[3])
    return (A + B) / (2.0 * C)


def get_ear_for_frame(base64_image):
    """
    Returns the average EAR (both eyes) for one frame, or None if no face
    was detected in that frame.
    """
    image_array = decode_base64_image(base64_image)
    faces = detector(image_array)

    if len(faces) == 0:
        return None

    shape = predictor(image_array, faces[0])
    coords = np.array([(shape.part(i).x, shape.part(i).y) for i in range(68)])

    left_eye = coords[LEFT_EYE]
    right_eye = coords[RIGHT_EYE]

    left_ear = eye_aspect_ratio(left_eye)
    right_ear = eye_aspect_ratio(right_eye)

    return (left_ear + right_ear) / 2.0


def detect_blink_in_sequence(base64_image_list):
    """
    Takes a list of base64 frames (captured ~100-150ms apart) and returns
    True if a genuine blink pattern (open -> closed -> open) is detected.
    """
    ear_values = []
    for frame in base64_image_list:
        ear = get_ear_for_frame(frame)
        if ear is not None:
            ear_values.append(ear)

    if len(ear_values) < 5:
        # Not enough valid frames with a detected face to judge reliably
        return False

    closed_frame_count = 0
    blink_detected = False

    for ear in ear_values:
        if ear < EAR_THRESHOLD:
            closed_frame_count += 1
        else:
            if closed_frame_count >= CONSECUTIVE_FRAMES:
                blink_detected = True
            closed_frame_count = 0

    # Catch a blink that ended right at the last frame
    if closed_frame_count >= CONSECUTIVE_FRAMES:
        blink_detected = True

    return blink_detected
