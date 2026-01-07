import threading
import requests
import base64
import json
import time
from pathlib import Path
import os
import django
from django.conf import settings

# Setup Django standalone to access models/settings if needed (mostly for paths)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

def get_test_image():
    # Find a valid image
    media_root = Path(settings.MEDIA_ROOT)
    students_dir = media_root / 'students'
    for student in students_dir.iterdir():
        if student.is_dir():
            orig = student / 'original'
            if orig.exists():
                imgs = list(orig.glob('*.jpg')) + list(orig.glob('*.png'))
                if imgs:
                    with open(imgs[0], 'rb') as f:
                        return base64.b64encode(f.read()).decode('utf-8')
    return None

def run_concurrent_requests(url, token, image_b64, num_requests=20):
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    payload = {'image': image_b64}
    
    def send_request(idx):
        try:
            print(f"Start req {idx}")
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            print(f"End req {idx}: {resp.status_code}")
        except Exception as e:
            print(f"Error req {idx}: {e}")

    threads = []
    print(f"Spawning {num_requests} concurrent requests...")
    for i in range(num_requests):
        t = threading.Thread(target=send_request, args=(i,))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()

if __name__ == "__main__":
    # 1. Get Token
    # Assuming test_live_post.py logic for getting token works and user exists
    from django.contrib.auth import get_user_model
    from rest_framework_simplejwt.tokens import RefreshToken
    
    User = get_user_model()
    user = User.objects.filter(username='test_faculty').first()
    if not user:
        print("User test_faculty not found. Run test_live_post.py first to create it.")
        exit(1)
        
    refresh = RefreshToken.for_user(user)
    token = str(refresh.access_token)
    
    # 2. Get Image
    img = get_test_image()
    if not img:
        print("No images found.")
        exit(1)
        
    # 3. Run
    run_concurrent_requests('http://127.0.0.1:8000/api/recognize/', token, img, num_requests=10)
