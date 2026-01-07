import os
import sys
import django
import numpy as np
import pickle
import cv2
from pathlib import Path

# Setup Django if run directly
if __name__ == "__main__":
    PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if PROJECT_ROOT not in sys.path:
        sys.path.append(PROJECT_ROOT)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
    django.setup()

from django.conf import settings
# from core.deepface_handler import get_deepface_handler (Not used here anymore)

# Helper for Safe Printing
# Helper for Safe Printing
def safe_print(msg):
    try:
        from django.conf import settings
        log_path = Path(settings.BASE_DIR) / "debug.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
    except:
        pass

def generate_embeddings(usn):
    """
    Generates embeddings for a specific student (USN) and updates the pickle file.
    Assumes images in student's 'augmented' folder are already cropped/aligned faces.
    """
    STUDENTS_DIR = Path(settings.MEDIA_ROOT) / "students"
    EMB_DIR = Path(settings.MEDIA_ROOT) / "embeddings"
    EMB_PKL_PATH = EMB_DIR / "embeddings.pkl"
    
    student_root = STUDENTS_DIR / usn
    if not student_root.exists():
        safe_print(f"[ERROR] Student folder not found: {student_root}")
        return False, "Student folder not found"

    augmented_dir = student_root / "augmented"
    
    # We scan the 'augmented' folder, which contains all valid training images
    folders_to_scan = [augmented_dir]
    
    embeddings = []
    # We scan the 'augmented' folder, which contains all valid training images
    folders_to_scan = [augmented_dir]
    
    embeddings = []
    
    # Use ArcFace ONNX Embedder as requested
    from core.arcface_embedder import ArcFaceEmbedder
    embedder = ArcFaceEmbedder()
    
    count = 0
    fail_count = 0
    
    safe_print(f"[INFO] Generating embeddings for {usn}...")
    
    for folder in folders_to_scan:
        if not folder.exists(): 
            safe_print(f"[WARN] Folder not found: {folder}")
            continue
        
        for img_file in folder.glob("*.*"):
            if img_file.suffix.lower() not in ['.jpg', '.jpeg', '.png']:
                continue
                
            try:
                # Read image
                img = cv2.imread(str(img_file))
                if img is None: continue
                
                # Get Embedding
                # We assume images in 'augmented' are ALREADY CROPPED FACES
                # So we tell handler just to get embedding using ONNX ArcFace
                emb = embedder.get_embedding(img)
                
                if emb is not None:
                    embeddings.append(emb)
                    count += 1
                else:
                    fail_count += 1
                    
            except Exception as e:
                safe_print(f"    [WARN] Failed {img_file.name}: {e}")
                fail_count += 1

    safe_print(f"  [STATS] Generated {count} embeddings (Failed: {fail_count})")
    
    if not embeddings:
        return False, "No embeddings generated"

    # Calculate average embedding
    avg_embedding = np.mean(embeddings, axis=0)
    
    # Load existing embeddings data
    data = {}
    if EMB_PKL_PATH.exists():
        try:
            with open(EMB_PKL_PATH, "rb") as f:
                data = pickle.load(f)
        except Exception as e:
            safe_print(f"[WARN] Failed to load pickle: {e}. Creating new.")
            data = {}
            
    # Update data
    data[usn] = avg_embedding
    
    # Save back to disk
    EMB_DIR.mkdir(parents=True, exist_ok=True)
    with open(EMB_PKL_PATH, "wb") as f:
        pickle.dump(data, f)
        
    safe_print(f"  [SUCCESS] Updated embedding for {usn}. Total students: {len(data)}")
    return True, "Embeddings updated"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        safe_print("Usage: python generate_embeddings.py <USN>")
    else:
        generate_embeddings(sys.argv[1])
