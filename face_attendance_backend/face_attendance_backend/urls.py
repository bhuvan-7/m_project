# face_attendance_backend/urls.py (project-level)

from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.conf import settings
from django.conf.urls.static import static

from core.views import api_root  # 👈 added
from core.views import StudentOnlyView, FacultyOnlyView, web_capture_upload

from django.urls import path, include

urlpatterns = [
    # Landing root
    path("", api_root, name="api_root"),   # 👈 now / will show API root

    # Admin
    path("admin/", admin.site.urls),

    # Core app endpoints
    path("api/", include("core.urls")),

    # JWT authentication
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # Role-based views
    path("api/student-only/", StudentOnlyView.as_view(), name="student_only"),
    path("api/faculty-only/", FacultyOnlyView.as_view(), name="faculty_only"),

    # Direct access to face capture upload
    path("api/web-capture-upload/", web_capture_upload, name="web_capture_upload"),

     path("api/", include("core.urls")),
]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
