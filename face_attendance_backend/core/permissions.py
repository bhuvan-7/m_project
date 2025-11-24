# core/permissions.py
from rest_framework.permissions import BasePermission, SAFE_METHODS

class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request.user and request.user.is_staff

class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.user == request.user or request.user.is_staff

class CanRegisterFace(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated

# 🔹 Add these new ones:
class IsStudent(BasePermission):
    """Allow access only to users with role 'student'."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and getattr(request.user, "role", None) == "student")

class IsFaculty(BasePermission):
    """Allow access only to users with role 'faculty'."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and getattr(request.user, "role", None) == "faculty")
