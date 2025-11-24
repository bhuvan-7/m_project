# core/rebuild_embeddings.py

import os
import sys
import django
import numpy as np
import pickle
from keras_facenet import FaceNet
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import LabelEncoder, normalize
from PIL import Image

# -------------------
# Setup Django (for -m execution)
# -------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
django.setup()

from django.conf import settings

# -------------------
# Paths
# -------------------
STUDENTS_DIR = os.path.join(settings.MEDIA_ROOT, "students")
EMB_DIR = os.path.join(settings.MEDIA_ROOT, "embeddings")
os.makedirs(EMB_DIR, exist_ok=True)

EMB_PATH = os.path.join(EMB_DIR, "embeddings.npz")
CLF_PATH = os.path.join(EMB_DIR, "classifier.pkl")
ENC_PATH = os.path.join(EMB_DIR, "label_encoder.pkl")

# -------------------
# FaceNet Embedder
# -------------------
_embedder = FaceNet()

def prewhiten(x: np.ndarray) -> np.ndarray:
    """Standardize mean/variance of image pixels."""
    mean, std = np.mean(x), np.std(x)
    std_adj = np.maximum(std, 1.0 / np.sqrt(x.size))
    return (x - mean) / std_adj

def get_embedding(face_pixels: np.ndarray) -> np.ndarray:
    """Return L2-normalized FaceNet embedding."""
    arr = np.asarray(face_pixels).astype("float32")
    if arr.shape != (160, 160, 3):
        raise ValueError("get_embedding expects a (160,160,3) RGB image")
    arr = prewhiten(arr)
    embeddings = _embedder.embeddings([arr])
    emb = embeddings[0]
    return normalize(emb.reshape(1, -1))[0]

# -------------------
# Rebuild Function
# -------------------
def rebuild_embeddings():
    X, y = [], []

    if not os.path.isdir(STUDENTS_DIR):
        print(f"[ERROR] Students folder not found: {STUDENTS_DIR}")
        return

    for student_id in sorted(os.listdir(STUDENTS_DIR)):
        student_root = os.path.join(STUDENTS_DIR, student_id)
        if not os.path.isdir(student_root):
            continue

        total_images = 0
        for subfolder in ["original", "augmented"]:
            folder_path = os.path.join(student_root, subfolder)
            if not os.path.isdir(folder_path):
                continue

            for filename in sorted(os.listdir(folder_path)):
                if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
                    continue
                img_path = os.path.join(folder_path, filename)
                try:
                    img = Image.open(img_path).convert("RGB").resize((160, 160))
                    embedding = get_embedding(img)
                    X.append(embedding)
                    y.append(student_id)
                    total_images += 1
                except Exception as e:
                    print(f"[WARN] Skipping {img_path}: {e}")

        print(f"[DEBUG] {student_id}: {total_images} images processed.")

    if not X:
        print("[ERROR] No embeddings generated. Check dataset folders.")
        return

    X, y = np.array(X), np.array(y)

    # Save embeddings
    np.savez_compressed(EMB_PATH, X=X, y=y)

    # Encode labels
    label_encoder = LabelEncoder()
    y_encoded = label_encoder.fit_transform(y)

    with open(ENC_PATH, "wb") as f:
        pickle.dump(label_encoder, f)

    if len(label_encoder.classes_) > 1:
        # ✅ KNN classifier (robust for small-medium datasets)
        classifier = KNeighborsClassifier(n_neighbors=3, metric="euclidean")
        classifier.fit(X, y_encoded)

        with open(CLF_PATH, "wb") as f:
            pickle.dump(classifier, f)

        print(f"[INFO] ✅ Rebuild complete → {len(label_encoder.classes_)} students, {len(X)} embeddings saved.")
    else:
        if os.path.exists(CLF_PATH):
            os.remove(CLF_PATH)
        print("[WARN] Only one class found → classifier not trained.")

# -------------------
# Entrypoint
# -------------------
if __name__ == "__main__":
    rebuild_embeddings()
