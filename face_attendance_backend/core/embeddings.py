# core/embeddings.py

import os
import logging
import numpy as np
import pickle
import cv2
import insightface
from insightface.app import FaceAnalysis
from insightface.utils import face_align
from django.conf import settings
from PIL import Image

# Paths inside MEDIA_ROOT/embeddings
EMB_DIR = os.path.join(settings.MEDIA_ROOT, "embeddings")
os.makedirs(EMB_DIR, exist_ok=True)

EMB_PATH = os.path.join(EMB_DIR, "embeddings.npz")
CLF_PATH = os.path.join(EMB_DIR, "classifier.pkl")
ENC_PATH = os.path.join(EMB_DIR, "label_encoder.pkl")

# Path to the custom ONNX model
MODEL_PATH = os.path.join(settings.BASE_DIR, "models", "w600k_r50.onnx")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load InsightFace (ArcFace) - Singleton
# buffalo_l includes detection (SCRFD) and recognition (ArcFace w/ ResNet100)
# We use it primarily for detection now.
_det_app = FaceAnalysis(allowed_modules=['detection'], name='buffalo_l', root='~/.insightface')
_det_app.prepare(ctx_id=0, det_size=(640, 640))

# Load Custom Recognition Model
if os.path.exists(MODEL_PATH):
    _rec_handler = insightface.model_zoo.get_model(MODEL_PATH)
    _rec_handler.prepare(ctx_id=0)
else:
    logger.error(f"Custom model not found at {MODEL_PATH}")
    _rec_handler = None

def _get_app():
    return _det_app

def get_embedding(img_bgr):
    """
    Return 512D normalized embedding using Custom ArcFace Model.
    Expects BGR numpy array (standard OpenCV format).
    """
    if _rec_handler is None:
        logger.error("Recognition model is not loaded.")
        return None

    # Detect faces
    faces = _det_app.get(img_bgr)
    
    if not faces:
        # Fallback details omitted
        return None
        
    # Assume the largest face is the target
    face = sorted(faces, key=lambda x: (x.bbox[2]-x.bbox[0]) * (x.bbox[3]-x.bbox[1]))[-1]
    
    # Align Face
    if hasattr(face, 'kps') and face.kps is not None:
        norm_face = face_align.norm_crop(img_bgr, landmark=face.kps)
        # Get Embedding
        embedding = _rec_handler.get(norm_face)
        # In some versions, get() returns list or invalid shape, check it
        # Usually for ONNX model handler in insightface, .get(img) returns embedding directly 
        # or we might need named outputs. 
        # Standard InsightFace model.get returns the embedding.
        
        # Check if embedding needs normalization (usually models output normalized, but let's ensure)
        # If it's a raw ONNX run, it might be different, but insightface.model_zoo.get_model wraps it.
        if isinstance(embedding, list):
             embedding = embedding[0]
             
        # Normalize just in case
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
            
        return embedding.flatten()
    
    return None

def generate_embeddings(student_root, label):
    """
    Generate embeddings for both 'original' and 'augmented' images of a student.
    Saves embeddings into media/embeddings and retrains classifier if >= 2 classes.
    """
    # Imports inside to avoid circular deps if any, but standard imports are top-level
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.preprocessing import LabelEncoder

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
                # InsightFace/OpenCV expects BGR
                img_pil = Image.open(img_path).convert('RGB')
                img_np = np.array(img_pil) 
                img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

                embedding = get_embedding(img_bgr)
                if embedding is not None:
                    X_new.append(embedding)
                    y_new.append(label)
                else:
                    logger.warning("No face detected in %s", filename)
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
