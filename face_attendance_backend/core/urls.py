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
)

urlpatterns = [
    # 🔐 JWT Authentication
    path("token/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # 🔒 Authenticated & Role-Based Endpoints
    path("protected/", protected_route, name="protected"),
    path("student-only/", StudentOnlyView.as_view(), name="student_only"),
    path("faculty-only/", FacultyOnlyView.as_view(), name="faculty_only"),

    # 📸 Faculty: Upload/Register student face data
    path("web-capture-upload/", web_capture_upload, name="web_capture_upload"),
    path("upload-face-images/", upload_face_images, name="upload_face_images"),

    # 🧑 Face Recognition Endpoint
    path("recognize/", recognize_view, name="recognize"),

    # 🌐 Root API View
    path("", api_root, name="api_root"),

    # Attendance control
    path("start_attendance/", web_capture_upload, name="start_attendance"),
    path("end_attendance/", web_capture_upload, name="end_attendance"),
]
