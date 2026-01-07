"""Batch-normalize existing registered face images to 112x112.

This script searches common media folders (media/student_faces and media/students),
backs up originals into a timestamped folder and replaces images with a
center-cropped + resized 112x112 version suitable for ArcFace.

Usage:
    python scripts/normalize_registered_faces.py

"""
import os
import cv2
import shutil
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "media")

TARGET = 112
BACKUP_DIR = os.path.join(MEDIA, "normalized_backups", datetime.now().strftime("%Y%m%d_%H%M%S"))

SEARCH_DIRS = [os.path.join(MEDIA, "student_faces"), os.path.join(MEDIA, "students")]

EXTS = {".jpg", ".jpeg", ".png"}

os.makedirs(BACKUP_DIR, exist_ok=True)

def normalize_face(face_bgr, target=TARGET):
    h, w = face_bgr.shape[:2]
    side = min(h, w)
    cx, cy = w // 2, h // 2
    x1 = max(0, cx - side // 2)
    y1 = max(0, cy - side // 2)
    crop = face_bgr[y1:y1+side, x1:x1+side]
    interp = cv2.INTER_CUBIC if side < target else cv2.INTER_LINEAR
    return cv2.resize(crop, (target, target), interpolation=interp)


def process_dir(base):
    count_total = 0
    count_changed = 0
    if not os.path.exists(base):
        return (0, 0)
    for root, dirs, files in os.walk(base):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext not in EXTS:
                continue
            path = os.path.join(root, f)
            try:
                img = cv2.imread(path)
                if img is None:
                    continue
                h, w = img.shape[:2]
                count_total += 1
                if h == TARGET and w == TARGET:
                    continue
                # backup
                rel = os.path.relpath(path, MEDIA)
                bk_path = os.path.join(BACKUP_DIR, rel)
                os.makedirs(os.path.dirname(bk_path), exist_ok=True)
                shutil.copy2(path, bk_path)
                # normalize and overwrite
                out = normalize_face(img, TARGET)
                cv2.imwrite(path, out)
                count_changed += 1
            except Exception as e:
                print(f"Skipping {path}: {e}")
    return (count_total, count_changed)


def main():
    total = 0
    changed = 0
    for d in SEARCH_DIRS:
        t, c = process_dir(d)
        total += t
        changed += c
    print(f"Processed {total} images, normalized {changed} images. Backups in: {BACKUP_DIR}")


if __name__ == '__main__':
    main()
