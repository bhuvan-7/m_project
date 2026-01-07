#!/usr/bin/env python
"""
Quick script to check user accounts in the database
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from django.contrib.auth import get_user_model
from core.models import Student

User = get_user_model()

output_file = "user_check_output.txt"

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("=" * 60 + "\n")
    f.write("FACULTY USERS:\n")
    f.write("=" * 60 + "\n")
    faculty_users = User.objects.filter(role='faculty')
    for user in faculty_users:
        f.write(f"Username: {user.username}\n")
        f.write(f"Email: {user.email}\n")
        f.write(f"Role: {user.role}\n")
        f.write(f"Is superuser: {user.is_superuser}\n")
        f.write(f"Has usable password: {user.has_usable_password()}\n")
        f.write(f"Is active: {user.is_active}\n")
        f.write("-" * 40 + "\n")

    f.write("\n" + "=" * 60 + "\n")
    f.write("STUDENT USERS:\n")
    f.write("=" * 60 + "\n")
    student_users = User.objects.filter(role='student')[:5]  # Show first 5
    for user in student_users:
        f.write(f"Username: {user.username}\n")
        f.write(f"Email: {user.email}\n")
        f.write(f"Role: {user.role}\n")
        f.write(f"Has usable password: {user.has_usable_password()}\n")
        try:
            student = user.student_profile
            f.write(f"USN: {student.usn}\n")
            f.write(f"Name: {student.first_name} {student.last_name}\n")
        except Student.DoesNotExist:
            f.write("No student profile found!\n")
        f.write("-" * 40 + "\n")

    f.write(f"\nTotal faculty: {faculty_users.count()}\n")
    f.write(f"Total students: {User.objects.filter(role='student').count()}\n")

print(f"Output written to {output_file}")
