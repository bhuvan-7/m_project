import os
import django
import shutil
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face_attendance_backend.settings")
django.setup()

from django.contrib.auth import get_user_model
from core.models import Student
from django.conf import settings

User = get_user_model()

# List of targets to delete (Username or Email)
TARGETS = [
    "test_faculty", 
    "test_dupe@example.com", 
    "test_student_registration@example.com",
    # "test_student" # Generic check
]

def delete_user(identifier):
    # Try finding by username first, then email
    user = User.objects.filter(username=identifier).first()
    if not user:
        user = User.objects.filter(email=identifier).first()
    
    if user:
        print(f"🗑️ Deleting User: {user.username} (Role: {user.role}, ID: {user.id})")
        
        # Check for associated student profile and files
        if hasattr(user, 'student_profile'):
            student = user.student_profile
            usn = student.usn
            print(f"   👤 Found Student Profile: {student.first_name} {student.last_name or ''} (USN: {usn})")
            
            # Delete files
            base_dir = Path(settings.MEDIA_ROOT) / "student_faces" / usn
            if base_dir.exists():
                shutil.rmtree(base_dir)
                print(f"   📂 Deleted face images directory: {base_dir}")
        
        user.delete()
        print(f"   ✅ User {identifier} deleted successfully.")
    else:
        print(f"⚠️ User {identifier} not found.")

print("--- Starting Cleanup ---")
for target in TARGETS:
    delete_user(target)
    
print("--- Cleanup Complete ---")
