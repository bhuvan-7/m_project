# core/rebuild_embeddings.py
import os
import sys
import django
import numpy as np
import pickle
import cv2
from PIL import Image
from pathlib import Path

# -------------------
# Setup Django (for -m execution)
# -------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
django.setup()

from django.conf import settings
from core.face_detector import SCRFDHandler
from core.arcface_handler import ArcFaceHandler

# -------------------
# Paths
# -------------------
STUDENTS_DIR = Path(settings.MEDIA_ROOT) / "students"
EMB_DIR = Path(settings.MEDIA_ROOT) / "embeddings"
EMB_DIR.mkdir(parents=True, exist_ok=True)
EMB_PKL_PATH = EMB_DIR / "embeddings.pkl"

# -------------------
# Rebuild Function
# -------------------
def rebuild_embeddings():
    if not STUDENTS_DIR.exists():
        print(f"[ERROR] Students folder not found: {STUDENTS_DIR}")
        return

    # Initialize models
    try:
        detector = SCRFDHandler()
        recognizer = ArcFaceHandler()
    except Exception as e:
        print(f"[ERROR] Failed to load models: {e}")
        return

    # Store: { "USN": mean_embedding_vector }
    student_embeddings = {}

    print(f"[INFO] Scanning {STUDENTS_DIR}...")

    # Walk through student folders
    if not STUDENTS_DIR.exists():
         # Maybe 'student_faces' is the actual dir? views.py uses 'student_faces' in _ensure
         # Let's check settings.MEDIA_ROOT
         pass

    # Actually in views.py: Path(settings.MEDIA_ROOT) / "student_faces" / usn
    # The PROPOSAL said STUDENTS_DIR = ... / "students". That might be wrong relative to views.py.
    # checking views.py line 95: base_dir = Path(settings.MEDIA_ROOT) / "student_faces" / usn
    # So I should align with that.
    
    STUDENTS_DIR_ACTUAL = Path(settings.MEDIA_ROOT) / "student_faces"
    if not STUDENTS_DIR_ACTUAL.exists():
        print(f"[WARN] {STUDENTS_DIR_ACTUAL} does not exist. Checking 'students'...")
        STUDENTS_DIR_ACTUAL = Path(settings.MEDIA_ROOT) / "students"

    if not STUDENTS_DIR_ACTUAL.exists():
        print(f"[ERROR] No student faces directory found.")
        return
        
    for student_id in sorted(os.listdir(STUDENTS_DIR_ACTUAL)):
        student_root = STUDENTS_DIR_ACTUAL / student_id
        if not student_root.is_dir(): continue

        print(f"Processing {student_id}...")
        embeddings = []
        
        folders_to_scan = [student_root / "original", student_root / "augmented"]
        
        for folder in folders_to_scan:
            if not folder.exists(): continue
            
            for img_file in folder.glob("*.*"):
                if img_file.suffix.lower() not in ['.jpg', '.jpeg', '.png']: continue
                
                try:
                    # Read
                    img = cv2.imread(str(img_file))
                    if img is None: continue
                    
                    # 1. Try to detect and align
                    faces = detector.detect(img)
                    
                    aligned_face = None
                    if faces:
                        # Best face
                        face = sorted(faces, key=lambda x: (x['bbox'][2]-x['bbox'][0]) * (x['bbox'][3]-x['bbox'][1]))[-1]
                        if len(face['kps']) == 5:
                            aligned_face = detector.align_face(img, face['kps'])
                    
                    # 2. Fallback
                    if aligned_face is None:
                        aligned_face = cv2.resize(img, (112, 112))
                        
                    # Get embedding
                    emb = recognizer.get_embedding(aligned_face)
                    if emb is not None:
                        embeddings.append(emb)
                        
                except Exception as e:
                    print(f"Error processing {img_file}: {e}")

        if embeddings:
            # Calculate mean embedding
            # Stack: (N, 512)
            emb_stack = np.stack(embeddings)
            mean_emb = np.mean(emb_stack, axis=0)
            
            # Re-normalize
            norm = np.linalg.norm(mean_emb)
            if norm > 0:
                mean_emb = mean_emb / norm
                
            student_embeddings[student_id] = mean_emb
            print(f"  -> {student_id}: {len(embeddings)} images used. Mean embedding generated.")
        else:
            print(f"  -> {student_id}: No valid embeddings found.")

    # Save to disk
    if student_embeddings:
        with open(EMB_PKL_PATH, "wb") as f:
            pickle.dump(student_embeddings, f)
        print(f"[SUCCESS] Saved {len(student_embeddings)} student embeddings to {EMB_PKL_PATH}")
    else:
        print("[WARN] No embeddings generated.")

if __name__ == "__main__":
    rebuild_embeddings()
