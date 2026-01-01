from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from core.views import (
    CustomTokenObtainPairView,
    protected_route,
    StudentOnlyView,
    FacultyOnlyView,
    web_capture_upload,
    upload_face_images,
    recognize_view,
    api_root,
    dashboard_stats,
    start_attendance,
    end_attendance,
    student_dashboard,
    faculty_attendance_records,
    send_otp,
    verify_otp,
    reset_password,
)

urlpatterns = [
    # 🔐 JWT Authentication
    path("token/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # 🔒 Authenticated & Role-Based Endpoints
    path("protected/", protected_route, name="protected"),
    path("student-only/", StudentOnlyView.as_view(), name="student_only"),
    path("faculty-only/", FacultyOnlyView.as_view(), name="faculty_only"),
    
    # 📊 Student Dashboard
    path("student-dashboard/", student_dashboard, name="student_dashboard"),
    
    # 📊 Faculty Attendance Records
    path("faculty-attendance-records/", faculty_attendance_records, name="faculty_attendance_records"),

    # 📸 Faculty: Upload/Register student face data
    path("web-capture-upload/", web_capture_upload, name="web_capture_upload"),
    path("upload-face-images/", upload_face_images, name="upload_face_images"),

    # 🧑 Face Recognition Endpoint
    path("recognize/", recognize_view, name="recognize"),

    # 📊 Faculty Dashboard Stats
    path("dashboard-stats/", dashboard_stats, name="dashboard_stats"),

    # 🌐 Root API View
    path("", api_root, name="api_root"),

    # Attendance control
    path("start-attendance/", start_attendance, name="start_attendance"),
    path("end-attendance/", end_attendance, name="end_attendance"),

    # 🔑 Forgot Password
    path("send-otp/", send_otp, name="send_otp"),
    path("verify-otp/", verify_otp, name="verify_otp"),
    path("reset-password/", reset_password, name="reset_password"),
]
