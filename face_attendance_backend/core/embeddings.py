# core/embeddings.py

import os
import logging
import numpy as np
import pickle
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import LabelEncoder, normalize
from django.conf import settings
import cv2
from .arcface_embedder import ArcFaceEmbedder
from .deepface_handler import get_deepface_handler

# Paths inside MEDIA_ROOT/embeddings
EMB_DIR = os.path.join(settings.MEDIA_ROOT, "embeddings")
os.makedirs(EMB_DIR, exist_ok=True)

EMB_PATH = os.path.join(EMB_DIR, "embeddings.npz")
CLF_PATH = os.path.join(EMB_DIR, "classifier.pkl")
ENC_PATH = os.path.join(EMB_DIR, "label_encoder.pkl")

logger = logging.getLogger(__name__)

_embedder = ArcFaceEmbedder()
_deepface = get_deepface_handler()

def _get_embedder():
    return _embedder

def get_embedding_from_bgr(face_bgr):
    """Return L2-normalized ArcFace embedding for a 112x112 BGR face image."""
    arr = np.asarray(face_bgr)
    if arr.ndim != 3 or arr.shape[:2] != (112, 112):
        # try resize
        arr = cv2.resize(arr, (112, 112))
    emb = _embedder.get_embedding(arr)
    return emb


def get_embedding_for_image(pil_image):
    """Accept a PIL Image (RGB) or numpy array (BGR/RGB), align via DeepFace and return shape (1,512) embedding."""
    try:
        # Convert PIL to BGR numpy if necessary
        if hasattr(pil_image, 'convert'):
            rgb = pil_image.convert('RGB')
            arr = np.asarray(rgb)
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        else:
            # assume numpy array
            arr = np.asarray(pil_image)
            # if looks like RGB convert
            if arr.shape[-1] == 3:
                bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if arr.dtype == np.uint8 else arr
            else:
                bgr = arr

        # Align using DeepFaceHandler (it will return BGR crop)
        aligned = _deepface.get_aligned_face(bgr)
        if aligned is None:
            raise ValueError('No face detected/aligned')

        emb = get_embedding_from_bgr(aligned).reshape(1, -1)
        return emb
    except Exception as e:
        logger.exception('get_embedding_for_image failed: %s', e)
        raise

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
                # Read aligned face saved during registration (BGR)
                img_bgr = cv2.imread(img_path)
                if img_bgr is None:
                    raise ValueError('Failed to read image')
                embedding = get_embedding_from_bgr(img_bgr)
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
        # Remove any existing embeddings for this label to avoid duplicates on re-registration
        try:
            mask = (y_old != label)
            X_old_filtered = X_old[mask]
            y_old_filtered = y_old[mask]
        except Exception:
            # If shapes/types unexpected, fall back to conservative concat
            X_old_filtered = X_old
            y_old_filtered = y_old

        X = np.concatenate((X_old_filtered, X_new), axis=0)
        y = np.concatenate((y_old_filtered, y_new), axis=0)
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

    # Also save per-student average embeddings (embeddings.pkl) for quick lookup
    try:
        avg_map = {}
        for cls in np.unique(y):
            cls_idx = np.where(y == cls)[0]
            if len(cls_idx) > 0:
                avg_map[cls] = np.mean(X[cls_idx], axis=0)

        pkl_path = os.path.join(EMB_DIR, "embeddings.pkl")
        with open(pkl_path, "wb") as f:
            pickle.dump(avg_map, f)
        logger.info("Saved embeddings.pkl with %d entries", len(avg_map))
    except Exception as e:
        logger.warning("Failed to save embeddings.pkl: %s", e)

    return {"embeddings_added": len(X_new), "total_embeddings": len(X)}
