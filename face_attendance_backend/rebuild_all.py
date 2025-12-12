#!/usr/bin/env python3
"""
Rebuild all embeddings and retrain classifier.
Run this after you've uploaded new face images for students.
"""

import os
import sys
import django

# Setup Django
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
django.setup()

from django.conf import settings
from core.models import Student
from core.embeddings import generate_embeddings
from core.train_classifier import train_classifier

def rebuild_all():
    """Rebuild embeddings for all students and retrain classifier."""
    
    students_dir = os.path.join(settings.MEDIA_ROOT, "students")
    emb_dir = os.path.join(settings.MEDIA_ROOT, "embeddings")
    emb_path = os.path.join(emb_dir, "embeddings.npz")
    clf_path = os.path.join(emb_dir, "classifier.pkl")
    enc_path = os.path.join(emb_dir, "label_encoder.pkl")
    
    print("=" * 60)
    print("REBUILDING ALL EMBEDDINGS AND CLASSIFIER")
    print("=" * 60)
    
    # Clear old embeddings and models
    print("\nClearing old embeddings and models...")
    for fpath in [emb_path, clf_path, enc_path]:
        if os.path.exists(fpath):
            os.remove(fpath)
            print(f"   Deleted {os.path.basename(fpath)}")
    
    # Get all students from database
    students = Student.objects.all()
    if not students.exists():
        print("❌ No students found in database!")
        return
    
    print(f"\nFound {students.count()} students in database\n")
    
    # Generate embeddings for each student
    successful = 0
    for student in students:
        student_folder = os.path.join(students_dir, student.usn)
        if not os.path.exists(student_folder):
            print(f"Skip {student.usn} - folder not found")
            continue
        
        print(f"Processing {student.usn} ({student.first_name} {student.last_name})")
        try:
            result = generate_embeddings(student_folder, student.usn)
            print(f"   Generated {result['embeddings_added']} embeddings")
            successful += 1
        except Exception as e:
            print(f"   Error: {e}")
    
    print(f"\nProcessed {successful}/{students.count()} students")
    print("=" * 60 + "\n")
    
    # Retrain classifier
    print("TRAINING CLASSIFIER...")
    try:
        train_classifier(use_knn=True, n_neighbors=3)
        print("\nREBUILD COMPLETE! Classifier is ready for recognition.")
    except Exception as e:
        print(f"\nClassifier training failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    rebuild_all()
