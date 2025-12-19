# core/embeddings.py

import os
import logging
import numpy as np
import pickle
from keras_facenet import FaceNet
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import LabelEncoder, normalize
from PIL import Image
from django.conf import settings

# Paths inside MEDIA_ROOT/embeddings
EMB_DIR = os.path.join(settings.MEDIA_ROOT, "embeddings")
os.makedirs(EMB_DIR, exist_ok=True)

EMB_PATH = os.path.join(EMB_DIR, "embeddings.npz")
CLF_PATH = os.path.join(EMB_DIR, "classifier.pkl")
ENC_PATH = os.path.join(EMB_DIR, "label_encoder.pkl")

logger = logging.getLogger(__name__)

# Load FaceNet once (singleton)
_embedder = FaceNet()

def _get_embedder():
    return _embedder

def prewhiten(x: np.ndarray) -> np.ndarray:
    """Prewhiten image data to normalize mean and variance."""
    mean = np.mean(x)
    std = np.std(x)
    std_adj = np.maximum(std, 1.0 / np.sqrt(x.size))
    return (x - mean) / std_adj

def get_embedding(face_pixels):
    """Return L2-normalized FaceNet embedding for a 160x160 RGB face image."""
    arr = np.asarray(face_pixels).astype("float32")
    if arr.ndim != 3 or arr.shape[:2] != (160, 160):
        raise ValueError("get_embedding expects (160,160,3) RGB image")
    
    # FaceNet.embeddings() expects a LIST of images, not a batch array
    # DON'T prewhiten - it destroys discriminative information for this model
    # Pass raw images directly
    embeddings = _embedder.embeddings([arr])
    embedding = embeddings[0]
    
    # L2 normalize
    embedding = normalize(embedding.reshape(1, -1))[0]
    return embedding

def generate_embeddings(student_root, label):
    """
    Generate embeddings for both 'original' and 'augmented' images of a student.
    Saves embeddings into media/embeddings and retrains classifier if >= 2 classes.
    """
    X_new, y_new = [], []

    for subfolder in ["original", "augmented"]:
        folder_path = os.path.join(student_root, subfolder)
        if not os.path.isdir(folder_path):
            logger.warning("Missing folder: %s", folder_path)
            continue

        for filename in sorted(os.listdir(folder_path)):
            if not filename.lower().endswith(('.jpg', '.jpeg', '.png')):
                continue
            img_path = os.path.join(folder_path, filename)
            try:
                img = Image.open(img_path).convert('RGB').resize((160, 160))
                arr = np.asarray(img)
                embedding = get_embedding(arr)
                X_new.append(embedding)
                y_new.append(label)
            except Exception as e:
                logger.warning("Skipping %s: %s", img_path, e)

    if not X_new:
        logger.warning("No valid images found for label '%s' in original+augmented", label)
        if os.path.exists(EMB_PATH):
            data = np.load(EMB_PATH, allow_pickle=True)
            return {"embeddings_added": 0, "total_embeddings": int(data['X'].shape[0])}
        return {"embeddings_added": 0, "total_embeddings": 0}

    logger.debug("Processed %d images (original+augmented) for label '%s'", len(X_new), label)

    X_new, y_new = np.array(X_new), np.array(y_new)

    # Load existing embeddings if they exist
    if os.path.exists(EMB_PATH):
        data = np.load(EMB_PATH, allow_pickle=True)
        X_old, y_old = data["X"], data["y"]
        X = np.concatenate((X_old, X_new), axis=0)
        y = np.concatenate((y_old, y_new), axis=0)
    else:
        X, y = X_new, y_new

    # Save updated embeddings
    np.savez_compressed(EMB_PATH, X=X, y=y)
    logger.info("Saved embeddings to %s (total_samples=%d)", EMB_PATH, len(X))

    # Train LabelEncoder
    label_encoder = LabelEncoder()
    label_encoder.fit(y)
    y_encoded = label_encoder.transform(y)

    # Train KNN classifier only when >= 2 classes
    classes_count = len(label_encoder.classes_)
    if classes_count > 1:
        # For normalized embeddings, euclidean distance is more reliable
        # (cosine distance doesn't work well on normalized vectors)
        classifier = KNeighborsClassifier(
            n_neighbors=min(3, classes_count - 1),
            metric="euclidean",
            weights="distance"
        )
        classifier.fit(X, y_encoded)

        with open(CLF_PATH, "wb") as f:
            pickle.dump(classifier, f)
        with open(ENC_PATH, "wb") as f:
            pickle.dump(label_encoder, f)

        logger.info("Embeddings updated → Total students: %d (KNN classifier saved)", classes_count)
    else:
        with open(ENC_PATH, "wb") as f:
            pickle.dump(label_encoder, f)
        if os.path.exists(CLF_PATH):
            try:
                os.remove(CLF_PATH)
            except Exception:
                pass
        logger.warning("Only one class found → classifier not trained yet (need >=2 classes).")

    logger.info("generate_embeddings result: embeddings_added=%d, total_embeddings=%d", len(X_new), len(X))

    return {"embeddings_added": len(X_new), "total_embeddings": len(X)}
