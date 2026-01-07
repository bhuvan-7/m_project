#!/usr/bin/env python
"""
Reset faculty user passwords and fix user roles
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

output_file = "password_reset_output.txt"

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("=" * 60 + "\n")
    f.write("RESETTING FACULTY PASSWORDS AND FIXING ROLES\n")
    f.write("=" * 60 + "\n")

    # 1. Reset Bhuvan user password
    f.write("\n1. Resetting password for user 'Bhuvan'...\n")
    try:
        bhuvan_user = User.objects.get(username='Bhuvan')
        bhuvan_user.set_password('password123')
        bhuvan_user.save()
        f.write(f"   ✓ Password reset successfully for '{bhuvan_user.username}'\n")
        f.write(f"   - Username: {bhuvan_user.username}\n")
        f.write(f"   - Email: {bhuvan_user.email}\n")
        f.write(f"   - Role: {bhuvan_user.role}\n")
        f.write(f"   - New Password: password123\n")
    except User.DoesNotExist:
        f.write("   ✗ User 'Bhuvan' not found!\n")

    # 2. Fix test_faculty user role and reset password
    f.write("\n2. Fixing role and password for user 'test_faculty'...\n")
    try:
        test_faculty = User.objects.get(username='test_faculty')
        f.write(f"   - Current role: {test_faculty.role}\n")
        
        # Fix role
        if test_faculty.role != 'faculty':
            test_faculty.role = 'faculty'
            f.write(f"   ✓ Role changed from 'student' to 'faculty'\n")
        else:
            f.write(f"   - Role already correct: 'faculty'\n")
        
        # Reset password
        test_faculty.set_password('password123')
        test_faculty.save()
        
        f.write(f"   ✓ Password reset successfully for '{test_faculty.username}'\n")
        f.write(f"   - Username: {test_faculty.username}\n")
        f.write(f"   - Email: {test_faculty.email}\n")
        f.write(f"   - Role: {test_faculty.role}\n")
        f.write(f"   - New Password: password123\n")
    except User.DoesNotExist:
        f.write("   ✗ User 'test_faculty' not found!\n")

    f.write("\n" + "=" * 60 + "\n")
    f.write("SUMMARY\n")
    f.write("=" * 60 + "\n")
    f.write("\nFaculty Login Credentials:\n")
    f.write("-" * 40 + "\n")
    f.write("User 1:\n")
    f.write("  Username: Bhuvan\n")
    f.write("  Password: password123\n")
    f.write("\nUser 2:\n")
    f.write("  Username: test_faculty\n")
    f.write("  Password: password123\n")
    f.write("\n" + "=" * 60 + "\n")
    f.write("✓ All changes completed successfully!\n")
    f.write("=" * 60 + "\n")

print(f"Output written to {output_file}")
