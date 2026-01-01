from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

# Custom user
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


class AttendanceSession(models.Model):
    faculty = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="attendance_sessions")
    period = models.CharField(max_length=10)
    date = models.DateField(default=timezone.now)
    class_strength = models.IntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(blank=True, null=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"Session {self.date} - Period {self.period} ({'Active' if self.active else 'Ended'})"


class Attendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField()
    period = models.CharField(max_length=10)
    status = models.CharField(max_length=10, default="Present")  # Present/Absent
    marked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "date", "period")

    def __str__(self):
        return f"{self.student.usn} - {self.date} - {self.period} - {self.status}"


class PasswordResetOTP(models.Model):
    email = models.EmailField()
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def is_valid(self):
        from django.utils import timezone
        return timezone.now() < self.expires_at

    def __str__(self):
        return f"OTP for {self.email} ({self.otp})"

