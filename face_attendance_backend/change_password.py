#!/usr/bin/env python
"""
Change faculty password to bhuvi$786
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance_backend.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

output_file = "password_change_output.txt"

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("=" * 60 + "\n")
    f.write("CHANGING FACULTY PASSWORD TO bhuvi$786\n")
    f.write("=" * 60 + "\n\n")

    # Change Bhuvan user password
    f.write("Changing password for user 'Bhuvan'...\n")
    try:
        bhuvan_user = User.objects.get(username='Bhuvan')
        bhuvan_user.set_password('bhuvi$786')
        bhuvan_user.save()
        f.write(f"   ✓ Password changed successfully for '{bhuvan_user.username}'\n")
        f.write(f"   - Username: {bhuvan_user.username}\n")
        f.write(f"   - Email: {bhuvan_user.email}\n")
        f.write(f"   - Role: {bhuvan_user.role}\n")
        f.write(f"   - New Password: bhuvi$786\n")
    except User.DoesNotExist:
        f.write("   ✗ User 'Bhuvan' not found!\n")

    f.write("\n" + "=" * 60 + "\n")
    f.write("SUMMARY\n")
    f.write("=" * 60 + "\n\n")
    f.write("✓ Password changed successfully!\n\n")
    f.write("You can now login with:\n")
    f.write("-" * 40 + "\n")
    f.write("Django Admin & Faculty Portal:\n")
    f.write("  Username: Bhuvan\n")
    f.write("  Password: bhuvi$786\n")
    f.write("\n" + "=" * 60 + "\n")

print(f"Output written to {output_file}")
