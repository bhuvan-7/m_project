import os
import sys
import time
import base64
import json
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
import django
django.setup()

import requests
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings

User = get_user_model()

# Create/get a test user for token
username = 'test_faculty'
password = 'TestPass123!'
email = 'test_faculty@example.com'
user, created = User.objects.get_or_create(username=username, defaults={'email': email})
if created:
    user.set_password(password)
    user.is_staff = True
    user.is_superuser = True
    user.save()
    print('Created test user:', username)
else:
    print('Using existing user:', username)

# Generate JWT token
refresh = RefreshToken.for_user(user)
access_token = str(refresh.access_token)
print('Generated access token (truncated):', access_token[:40] + '...')

# Wait for server to be available
url_root = 'http://127.0.0.1:8000'
health_url = url_root + '/api/'
for i in range(10):
    try:
        r = requests.get(health_url, timeout=2)
        print('Server responded to GET /api/ with', r.status_code)
        break
    except Exception as e:
        print('Server not ready yet, retrying...', e)
        time.sleep(1)
else:
    print('Server did not start; aborting.')
    sys.exit(1)

# Prepare image list: pick one image per student original folder (up to 3)
media_root = Path(settings.MEDIA_ROOT)
students_dir = media_root / 'students'
image_paths = []
for student in sorted(students_dir.iterdir()):
    if not student.is_dir():
        continue
    orig = student / 'original'
    if orig.exists():
        imgs = sorted([p for p in orig.iterdir() if p.suffix.lower() in ('.jpg', '.jpeg', '.png')])
        if imgs:
            image_paths.append(imgs[0])
    if len(image_paths) >= 3:
        break

if not image_paths:
    print('No images found to POST. Aborting.')
    sys.exit(2)

headers = {
    'Authorization': f'Bearer {access_token}',
    'Content-Type': 'application/json'
}

for idx, img_path in enumerate(image_paths, start=1):
    with open(img_path, 'rb') as f:
        b = f.read()
    b64 = base64.b64encode(b).decode('utf-8')
    # recognize_view expects raw base64 string (no data URI prefix)
    payload = {
        'image': b64,
        'period': 'Test'
    }
    print('\nPOSTing sample image', img_path)
    try:
        r = requests.post(url_root + '/api/recognize/', headers=headers, json=payload, timeout=10)
        print('Status:', r.status_code)
        try:
            print('Response JSON:', json.dumps(r.json(), indent=2))
        except Exception:
            print('Response text:', r.text)
    except Exception as e:
        print('POST failed:', e)

print('\nDone.')
