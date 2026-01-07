import sys
import os
import pickle
import base64
from pathlib import Path
import numpy as np
import cv2

# Ensure Django settings are configured when importing project modules
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
try:
    import django
    django.setup()
except Exception:
    # If django isn't available in this environment, imports will fail later.
    pass

BASE = Path(__file__).resolve().parent
MEDIA = BASE / "media"

def load_classifier():
    emb_dir = MEDIA / "embeddings"
    with open(emb_dir / "classifier.pkl", "rb") as f:
        clf = pickle.load(f)
    with open(emb_dir / "label_encoder.pkl", "rb") as f:
        le = pickle.load(f)
    return clf, le

def get_face_embedding(img_bgr):
    # Use existing project embedder
    from core.embeddings import get_embedding
    # detector used in views: MTCNN; reuse simple detection for crop
    from mtcnn import MTCNN
    detector = MTCNN()
    faces = detector.detect_faces(img_bgr)
    if not faces:
        return None
    x, y, w, h = faces[0]["box"]
    x, y = max(0, x), max(0, y)
    face = img_bgr[y:y+h, x:x+w]
    face_rgb = cv2.cvtColor(face, cv2.COLOR_BGR2RGB)
    face_resized = cv2.resize(face_rgb, (160, 160))
    emb = get_embedding(face_resized).reshape(1, -1)
    return emb

def debug_image(img_path):
    print("Debugging image:", img_path)
    img = cv2.imread(str(img_path))
    if img is None:
        print("Failed to read image")
        return

    emb = get_face_embedding(img)
    if emb is None:
        print("No face detected")
        return

    clf, le = load_classifier()
    print("Classifier type:", type(clf))
    print("Label encoder classes:", list(le.classes_))

    try:
        pred = clf.predict(emb)
        print("predict -> encoded:", pred)
        # map using label encoder if possible
        try:
            decoded = le.inverse_transform(pred)
            print("predict -> usn:", decoded)
        except Exception:
            print("Label encoder inverse failed")
    except Exception as e:
        print("predict failed:", e)

    if hasattr(clf, 'predict_proba'):
        try:
            probs = clf.predict_proba(emb)[0]
            top = np.argsort(probs)[::-1][:5]
            print("predict_proba top5 (enc idx:prob):", [(int(i), float(probs[i])) for i in top])
            if hasattr(le, 'classes_'):
                print("top5 labels:", [le.classes_[i] for i in top])
        except Exception as e:
            print("predict_proba failed:", e)
    elif hasattr(clf, 'decision_function'):
        try:
            df = clf.decision_function(emb)[0]
            # decision_function returns array with shape (n_classes,) for multi-class
            top = np.argsort(df)[::-1][:5]
            print("decision_function top5 (enc idx:score):", [(int(i), float(df[i])) for i in top])
            if hasattr(le, 'classes_'):
                print("top5 labels:", [le.classes_[i] for i in top])
        except Exception as e:
            print("decision_function failed:", e)
    else:
        print("No predict_proba or decision_function available on classifier")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python debug_single_predict.py <image_path>")
        sys.exit(1)
    p = Path(sys.argv[1])
    if p.is_dir():
        files = sorted([f for f in p.glob('*') if f.suffix.lower() in ('.jpg', '.jpeg', '.png')])
        mismatches = []
        total = 0
        for f in files:
            total += 1
            print('\n---', f.name, '---')
            try:
                debug_image(f)
            except Exception as e:
                print('Error on', f, e)
        print(f"\nDone. Processed {total} images.")
    else:
        debug_image(p)
