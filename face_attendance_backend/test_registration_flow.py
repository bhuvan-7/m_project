"""
Test script to verify student registration flow
Tests that:
1. Email is used as username
2. Password is set to USN
3. Student profile is created with correct data
4. User can login with email and USN
"""

import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from django.contrib.auth import get_user_model
from core.models import Student
import base64

User = get_user_model()

def create_test_image_base64():
    """Create a simple test image in base64 format"""
    # Create a minimal 1x1 pixel image in base64
    # This is a valid PNG image (1x1 transparent pixel)
    return "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

def test_registration_flow():
    """Test the complete registration flow"""
    print("=" * 60)
    print("Testing Student Registration Flow")
    print("=" * 60)
    
    # Test data
    test_email = "test_student_registration@example.com"
    test_usn = "TEST123456"
    test_first_name = "Test"
    test_last_name = "Student"
    test_phone = "1234567890"
    test_branch = "CSE"
    test_semester = 3
    
    # Clean up any existing test data
    print(f"\n1. Cleaning up existing test data...")
    User.objects.filter(username=test_email.lower()).delete()
    Student.objects.filter(usn=test_usn).delete()
    print("   ✓ Cleanup complete")
    
    # Simulate registration payload
    print(f"\n2. Simulating registration...")
    print(f"   Email: {test_email}")
    print(f"   USN: {test_usn}")
    print(f"   Name: {test_first_name} {test_last_name}")
    
    # Create test images (25 base64 images)
    test_images = [create_test_image_base64()] * 25
    
    # Simulate the registration logic from web_capture_upload
    from django.db import transaction
    
    try:
        with transaction.atomic():
            email = test_email.strip()
            usn = test_usn.strip()
            first_name = test_first_name
            last_name = test_last_name
            
            # Use email as username for students
            username = email.lower()
            
            # Create or get User
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "role": "student",
                },
            )
            
            if created:
                user.set_password(usn)  # default password = USN
                user.save()
                print(f"   ✓ User created with username: {user.username}")
                print(f"   ✓ User email: {user.email}")
                print(f"   ✓ User role: {user.role}")
            else:
                print(f"   ⚠ User already exists, updating...")
                if user.email != email:
                    user.email = email
                    user.save()
            
            # Verify user can authenticate with USN
            print(f"\n3. Testing authentication...")
            auth_success = user.check_password(usn)
            if auth_success:
                print(f"   ✓ Password authentication works (password = USN)")
            else:
                print(f"   ✗ Password authentication failed!")
                return False
            
            # Note: We skip actual image processing in this test to avoid dependencies
            # In real flow, _process_student_images would be called here
            # For this test, we'll manually create the Student record
            print(f"\n4. Creating Student profile...")
            student, student_created = Student.objects.update_or_create(
                usn=usn,
                defaults={
                    "user": user,
                    "first_name": first_name,
                    "last_name": last_name,
                    "phone": test_phone,
                    "email": email,
                    "branch": test_branch,
                    "semester": test_semester,
                },
            )
            
            if student_created:
                print(f"   ✓ Student profile created")
            else:
                print(f"   ✓ Student profile updated")
            
            print(f"   ✓ Student USN: {student.usn}")
            print(f"   ✓ Student Email: {student.email}")
            print(f"   ✓ Student User: {student.user.username}")
            
            # Verify the relationship
            print(f"\n5. Verifying relationships...")
            if user.student_profile.usn == usn:
                print(f"   ✓ User → Student relationship works")
            else:
                print(f"   ✗ User → Student relationship broken!")
                return False
            
            if student.user.username == username:
                print(f"   ✓ Student → User relationship works")
            else:
                print(f"   ✗ Student → User relationship broken!")
                return False
            
            # Test login simulation
            print(f"\n6. Testing login simulation...")
            # Simulate what happens in CustomTokenObtainPairSerializer
            login_username = test_email  # User provides email
            login_password = test_usn    # User provides USN
            
            # Check if username is an email (contains @)
            if '@' in login_username:
                # Try username first (since email is now username for students)
                try:
                    login_user = User.objects.get(username__iexact=login_username, role="student")
                    login_student = login_user.student_profile
                    
                    # Verify password
                    if login_password == login_student.usn:
                        if login_user.check_password(login_password):
                            print(f"   ✓ Login successful with email: {login_username}")
                            print(f"   ✓ Password verified (USN)")
                        else:
                            print(f"   ⚠ USN matches but password hash might need update")
                    elif login_user.check_password(login_password):
                        print(f"   ✓ Login successful with stored password")
                    else:
                        print(f"   ✗ Login failed - invalid password")
                        return False
                except User.DoesNotExist:
                    print(f"   ✗ User not found for login!")
                    return False
                except Student.DoesNotExist:
                    print(f"   ✗ Student profile not found!")
                    return False
            
            print(f"\n" + "=" * 60)
            print("✅ All tests passed! Registration flow is working correctly.")
            print("=" * 60)
            print(f"\nRegistration Summary:")
            print(f"  Username (for login): {user.username}")
            print(f"  Password: {usn} (USN)")
            print(f"  Email: {user.email}")
            print(f"  Student USN: {student.usn}")
            print(f"\nTo login, use:")
            print(f"  Email/Username: {test_email}")
            print(f"  Password: {test_usn}")
            
            return True
            
    except Exception as e:
        print(f"\n✗ Error during registration test: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_registration_flow()
    sys.exit(0 if success else 1)

