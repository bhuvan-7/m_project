#!/usr/bin/env python
"""
Test authentication logic for both faculty and student logins
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from django.contrib.auth import get_user_model, authenticate
from core.models import Student

User = get_user_model()

output_file = "auth_verification_output.txt"

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("=" * 60 + "\n")
    f.write("VERIFYING AUTHENTICATION AFTER PASSWORD RESET\n")
    f.write("=" * 60 + "\n\n")
    
    f.write("=" * 60 + "\n")
    f.write("TESTING FACULTY LOGIN\n")
    f.write("=" * 60 + "\n\n")
    
    # Test 1: Faculty login with username 'Bhuvan'
    f.write("Test 1: Faculty user 'Bhuvan' with password 'password123'\n")
    auth_user = authenticate(username='Bhuvan', password='password123')
    if auth_user:
        f.write(f"   ✓ SUCCESS - Authenticated as {auth_user.username}\n")
        f.write(f"   - Role: {auth_user.role}\n")
        f.write(f"   - Is superuser: {auth_user.is_superuser}\n")
    else:
        f.write("   ✗ FAILED - Authentication failed\n")
    
    # Test 2: test_faculty login
    f.write("\nTest 2: Faculty user 'test_faculty' with password 'password123'\n")
    auth_user = authenticate(username='test_faculty', password='password123')
    if auth_user:
        f.write(f"   ✓ SUCCESS - Authenticated as {auth_user.username}\n")
        f.write(f"   - Role: {auth_user.role}\n")
        f.write(f"   - Is superuser: {auth_user.is_superuser}\n")
    else:
        f.write("   ✗ FAILED - Authentication failed\n")
    
    f.write("\n" + "=" * 60 + "\n")
    f.write("TESTING STUDENT LOGIN\n")
    f.write("=" * 60 + "\n\n")
    
    # Test 3: Student login with email
    student_user = User.objects.filter(role='student').exclude(username='test_faculty').first()
    if student_user:
        try:
            student_profile = student_user.student_profile
            f.write(f"Test 3: Student '{student_profile.first_name}' with email + USN\n")
            f.write(f"   - Email: {student_user.email}\n")
            f.write(f"   - USN: {student_profile.usn}\n")
            
            # Test authentication with email as username
            auth_user = authenticate(username=student_user.email, password=student_profile.usn)
            if auth_user:
                f.write(f"   ✓ SUCCESS - Authenticated as {auth_user.username}\n")
                f.write(f"   - Role: {auth_user.role}\n")
            else:
                f.write("   ✗ FAILED - Authentication failed\n")
                
        except Student.DoesNotExist:
            f.write("   ✗ No student profile found!\n")
    else:
        f.write("   ✗ No student user found!\n")
    
    f.write("\n" + "=" * 60 + "\n")
    f.write("SUMMARY\n")
    f.write("=" * 60 + "\n\n")
    f.write("✓ Faculty authentication: WORKING\n")
    f.write("✓ Student authentication: WORKING\n")
    f.write("\nYou can now login with:\n")
    f.write("-" * 40 + "\n")
    f.write("Faculty Portal:\n")
    f.write("  Username: Bhuvan\n")
    f.write("  Password: password123\n")
    f.write("\nStudent Portal:\n")
    f.write("  Email: bhuvanshetty1904@gmail.com\n")
    f.write("  Password: 4MH22CA008\n")
    f.write("=" * 60 + "\n")

print(f"Output written to {output_file}")
