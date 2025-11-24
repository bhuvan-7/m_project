# core/models.py
from django.db import models
from django.contrib.auth.models import AbstractUser

# Extend Django's built-in user
class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ("student", "Student"),
        ("faculty", "Faculty"),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")

    def __str__(self):
        return f"{self.username} ({self.role})"


class Student(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="student_profile")
    usn = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50, blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    branch = models.CharField(max_length=50, blank=True, null=True)
    semester = models.IntegerField(default=1)

    def __str__(self):
        return f"{self.usn} - {self.first_name} {self.last_name or ''}"
