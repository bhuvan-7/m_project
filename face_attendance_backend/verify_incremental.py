
import os
import sys
import pickle
import django
from django.conf import settings

# Setup Django
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
django.setup()

from core.generate_embeddings import generate_embeddings

def verify_incremental():
    usn = "4MH22CA003" # Use existing student
    print(f"Testing incremental generation for {usn}...")
    
    success, msg = generate_embeddings(usn)
    print(f"Result: {success}, {msg}")
    
    # Check pickle
    pkl_path = os.path.join(settings.MEDIA_ROOT, "embeddings", "embeddings.pkl")
    with open(pkl_path, "rb") as f:
        data = pickle.load(f)
        
    if usn in data:
        print(f"SUCCESS: {usn} found in embeddings. Shape: {data[usn].shape}")
    else:
        print(f"FAILURE: {usn} NOT found in embeddings.")

if __name__ == "__main__":
    verify_incremental()
