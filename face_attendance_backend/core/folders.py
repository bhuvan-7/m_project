# core/folders.py
import os
import shutil
from django.conf import settings

def _ensure_student_folder(usn):
    """
    Ensures clean directories for a student's original and augmented images.
    Returns paths: (original_dir, augmented_dir)
    """
    base_dir = os.path.join(settings.MEDIA_ROOT, "students", usn)
    original_dir = os.path.join(base_dir, "original")
    augmented_dir = os.path.join(base_dir, "augmented")

    # Remove old folders to start fresh
    if os.path.exists(base_dir):
        shutil.rmtree(base_dir)

    os.makedirs(original_dir, exist_ok=True)
    os.makedirs(augmented_dir, exist_ok=True)

    return original_dir, augmented_dir
