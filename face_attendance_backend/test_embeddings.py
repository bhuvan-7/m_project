import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from pathlib import Path
import numpy as np
from PIL import Image
from django.conf import settings
from keras_facenet import FaceNet
from sklearn.preprocessing import normalize

def prewhiten(x: np.ndarray) -> np.ndarray:
    """Prewhiten image data to normalize mean and variance."""
    mean = np.mean(x)
    std = np.std(x)
    std_adj = np.maximum(std, 1.0 / np.sqrt(x.size))
    return (x - mean) / std_adj

embedder = FaceNet()

# Load 2 real images
student_dir = Path(settings.MEDIA_ROOT) / 'students' / '4MH22CA008' / 'original'
files = sorted([f for f in os.listdir(student_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])[:2]

print("=" * 60)
print("TEST 1: Direct FaceNet.embeddings() with raw images")
print("=" * 60)

raw_images = []
for fname in files:
    img_path = student_dir / fname
    img = Image.open(img_path).convert('RGB').resize((160, 160))
    arr = np.asarray(img).astype('float32')
    raw_images.append(arr)
    print(f"{fname}: mean={arr.mean():.2f}, std={arr.std():.2f}, min={arr.min():.0f}, max={arr.max():.0f}")

embeddings1 = embedder.embeddings(raw_images)
print(f"\nEmb0[:5]: {embeddings1[0][:5]}")
print(f"Emb1[:5]: {embeddings1[1][:5]}")
dist1 = np.linalg.norm(embeddings1[0] - embeddings1[1])
print(f"Distance: {dist1:.6f}")

print("\n" + "=" * 60)
print("TEST 2: FaceNet.embeddings() with prewhitened images")
print("=" * 60)

prewhite_images = []
for fname in files:
    img_path = student_dir / fname
    img = Image.open(img_path).convert('RGB').resize((160, 160))
    arr = np.asarray(img).astype('float32')
    arr_white = prewhiten(arr)
    prewhite_images.append(arr_white)
    print(f"{fname}: mean={arr_white.mean():.6f}, std={arr_white.std():.6f}")

embeddings2 = embedder.embeddings(prewhite_images)
print(f"\nEmb0[:5]: {embeddings2[0][:5]}")
print(f"Emb1[:5]: {embeddings2[1][:5]}")
dist2 = np.linalg.norm(embeddings2[0] - embeddings2[1])
print(f"Distance: {dist2:.6f}")

print("\n" + "=" * 60)
print("TEST 3: FaceNet.embeddings() then L2 normalize")
print("=" * 60)

embeddings3 = [normalize(e.reshape(1, -1))[0] for e in embeddings2]
print(f"Emb0[:5]: {embeddings3[0][:5]}")
print(f"Emb1[:5]: {embeddings3[1][:5]}")
dist3 = np.linalg.norm(embeddings3[0] - embeddings3[1])
print(f"Distance: {dist3:.6f}")

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print(f"Raw images distance:       {dist1:.6f} {'✓ DIFFERENT' if dist1 > 0.1 else '✗ IDENTICAL'}")
print(f"Prewhitened distance:      {dist2:.6f} {'✓ DIFFERENT' if dist2 > 0.1 else '✗ IDENTICAL'}")
print(f"Prewhitened + L2norm dist: {dist3:.6f} {'✓ DIFFERENT' if dist3 > 0.1 else '✗ IDENTICAL'}")
