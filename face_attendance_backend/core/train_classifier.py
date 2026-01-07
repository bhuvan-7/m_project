# core/train_classifier.py



import os

import sys

import django

import pickle

import numpy as np

from collections import Counter

from sklearn.neighbors import KNeighborsClassifier

from sklearn.preprocessing import LabelEncoder

from sklearn.svm import SVC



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

EMB_DIR = os.path.join(settings.MEDIA_ROOT, "embeddings")

EMB_PATH = os.path.join(EMB_DIR, "embeddings.npz")

CLF_PATH = os.path.join(EMB_DIR, "classifier.pkl")

ENC_PATH = os.path.join(EMB_DIR, "label_encoder.pkl")





# -------------------

# Train Classifier

# -------------------

def train_classifier(use_knn=False, n_neighbors=3):

    """Load embeddings and train classifier (KNN or SVC)."""



    if not os.path.exists(EMB_PATH):

        print(f"[ERROR] Embeddings file not found: {EMB_PATH}")

        return



    # Load embeddings

    data = np.load(EMB_PATH, allow_pickle=True)

    X, y = data["X"], data["y"]

    print(f"[INFO] Loaded embeddings  {X.shape[0]} samples, {len(set(y))} classes")



    if len(set(y)) < 2:

        print("[WARN] Only one class found  classifier not trained.")

        return



    # Show samples per class

    counts = Counter(y)

    for cls, cnt in counts.items():

        print(f"   - {cls}: {cnt} samples")



    # Encode labels

    label_encoder = LabelEncoder()

    y_encoded = label_encoder.fit_transform(y)



    # Choose classifier

    if use_knn:

        # [OK] KNN with euclidean distance (recommended for L2-normalized ArcFace embeddings)
        # For L2-normalized embeddings, euclidean works well for ArcFace vectors

        classifier = KNeighborsClassifier(

            n_neighbors=min(3, len(set(y)) - 1),  # Adaptive k

            metric="euclidean",

            weights="distance"

        )

        clf_name = f"KNN (k={classifier.n_neighbors}, euclidean, distance-weighted)"

    else:

        # [OK] Linear SVC with probability estimates

        classifier = SVC(

            kernel="linear",

            probability=True,

            C=1.0,

            random_state=42

        )

        clf_name = "SVC (linear, probability=True)"



    # Train

    classifier.fit(X, y_encoded)



    # Save classifier + label encoder

    with open(CLF_PATH, "wb") as f:

        pickle.dump(classifier, f)

    with open(ENC_PATH, "wb") as f:

        pickle.dump(label_encoder, f)



    print(f"[INFO] [OK] Classifier trained  {clf_name}")

    print(f"[INFO] Saved to {CLF_PATH} + {ENC_PATH}")





# -------------------

# Entrypoint

# -------------------

if __name__ == "__main__":

    # Default = SVC, switch to use_knn=True for KNN

    train_classifier(use_knn=False, n_neighbors=3)

