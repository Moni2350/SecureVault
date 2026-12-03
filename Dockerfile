FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake curl bzip2 libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download the 95 MB dlib model at build time instead of storing it in GitHub
RUN curl -L http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2 \
    | bunzip2 > shape_predictor_68_face_landmarks.dat

COPY . .
CMD gunicorn app:app --bind 0.0.0.0:${PORT:-5000} --workers 1 --timeout 120
