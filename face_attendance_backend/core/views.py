import os
import base64
import logging
import pickle
import numpy as np
from io import BytesIO
from PIL import Image
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.contrib.auth import get_user_model

from rest_framework.decorators import (
    api_view, permission_classes, parser_classes, authentication_classes
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status, views

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.permissions import IsStudent, IsFaculty

# === Models ===
from .models import Student, Attendance, AttendanceSession

# === Extra libs ===
import cv2
from datetime import date, datetime
from django.http import JsonResponse

# === ONNX Handlers ===
from core.face_detector import SCRFDHandler
from core.arcface_handler import ArcFaceHandler

logger = logging.getLogger(__name__)
User = get_user_model()

# =========================
# Global Model Instances
# =========================
_detector = None
_recognizer = None
_embeddings_cache = None # Dictionary { "USN": [embedding1, embedding2, ...] } or simplified { "USN": mean_embedding }

# === Constants for Recognition ===
COSINE_THRESHOLD = 0.40  # Open-set unknown threshold (Strict) 
# Note: For ArcFace, 0.4 is quite strict. Standard is ~0.6-0.8 depending on normalization.
# User requested 0.4 specifically. Since we use mean embeddings, 0.4 might be okay but could be tight. 
# We'll use 0.4 as requested first.

def get_models():
    """Lazy load ONNX models."""
    global _detector, _recognizer
    if _detector is None:
        try:
            _detector = SCRFDHandler()
        except Exception as e:
            logger.error(f"Failed to load standard SCRFD: {e}. Checking backup.")
            # Fallback check? No, user provided det_10g.onnx
            pass
            
    if _recognizer is None:
        _recognizer = ArcFaceHandler()
    return _detector, _recognizer

def get_stored_embeddings():
    """Load stored student embeddings from disk."""
    global _embeddings_cache
    if _embeddings_cache is None:
        path = Path(settings.MEDIA_ROOT) / "embeddings" / "embeddings.pkl"
        if path.exists():
            with open(path, "rb") as f:
                _embeddings_cache = pickle.load(f)
        else:
            _embeddings_cache = {}
    return _embeddings_cache

def reload_embeddings():
    """Force reload embeddings from disk."""
    global _embeddings_cache
    _embeddings_cache = None
    return get_stored_embeddings()

# =========================
# Helpers
# =========================
import shutil

def _ensure_student_folder(usn: str):
    base_dir = Path(settings.MEDIA_ROOT) / "student_faces" / usn
    original_dir = base_dir / "original"
    augmented_dir = base_dir / "augmented"

    # Clean start
    if original_dir.exists(): shutil.rmtree(original_dir)
    if augmented_dir.exists(): shutil.rmtree(augmented_dir)

    original_dir.mkdir(parents=True, exist_ok=True)
    augmented_dir.mkdir(parents=True, exist_ok=True)

    return str(original_dir), str(augmented_dir)

def _decode_base64_to_cv2(b64_string):
    """Convert base64 -> cv2 BGR image."""
    try:
        if "," in b64_string:
            b64_string = b64_string.split(",")[1]
        imgdata = base64.b64decode(b64_string)
        nparr = np.frombuffer(imgdata, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        logger.error(f"Base64 decode error: {e}")
        return None

# =========================
# Image Processing Logic
# =========================
def _process_student_images(usn, images, student_data, user):
    """
    Detects face, crops using alignment, saves to disk.
    Now uses core.face_detector.SCRFDHandler
    """
    detector, _ = get_models()
    if detector is None:
        print("❌ Detector model not initialized")
        return 0
        
    original_dir, augmented_dir = _ensure_student_folder(usn)
    saved_paths = []

    for idx, b64 in enumerate(images, start=1):
        save_path = os.path.join(original_dir, f"{usn}_orig_{idx}.jpg")
        img = _decode_base64_to_cv2(b64)

        if img is None: continue

        # Detect
        faces = detector.detect(img)
        if faces:
            # Largest face
            face = sorted(faces, key=lambda x: (x['bbox'][2]-x['bbox'][0]) * (x['bbox'][3]-x['bbox'][1]))[-1]
            
            # Align
            if len(face['kps']) == 5:
                aligned = detector.align_face(img, face['kps'])
                if aligned is not None:
                    cv2.imwrite(save_path, aligned)
                    saved_paths.append(save_path)
            else:
                # Fallback crop if kps missing (shouldn't happen with SCRFD)
                b = [int(c) for c in face['bbox']]
                crop = img[b[1]:b[3], b[0]:b[2]]
                if crop.size > 0:
                    cv2.resize(crop, (112, 112)) # simple resize
                    cv2.imwrite(save_path, crop)
                    saved_paths.append(save_path)
        else:
            print(f"⚠️ No face detected for image {idx}")

    if len(saved_paths) < 3:
        print(f"❌ Too few valid images for {usn}. Require 3+.")
        return 0

    # Save details
    Student.objects.update_or_create(
        usn=usn,
        defaults={
            "user": user,
            "first_name": student_data.get("first_name", ""),
            "last_name": student_data.get("last_name", ""),
            "phone": student_data.get("phone", ""),
            "email": student_data.get("email", ""),
            "branch": student_data.get("branch", ""),
            "semester": int(student_data.get("semester", 0) or 0),
        },
    )

    # Augment & Generate Embeddings
    # 1. Augment (just copying logic from previous, ensuring augment.py still works)
    # Note: augment_images should create variations of the *aligned* face now.
    from .augment import augment_images
    augment_images(original_dir, augmented_dir, num_augmented=50)

    # 2. Rebuild embeddings for ALL (safest to keep consistency) OR just this student.
    # For production, we should add just this student. 
    # Let's call a simplified "add_student_embeddings" function or run rebuild logic.
    # To follow the plan: "Refactor views.py...". 
    # We will trigger the rebuild script logic inline.
    
    from .rebuild_embeddings import rebuild_embeddings
    rebuild_embeddings() # This refreshes the pickle file

    return len(saved_paths)

# =========================
# Views
# =========================
@api_view(["GET"])
def api_root(request):
    return Response({"message": "API is working!"})


class StudentOnlyView(views.APIView):
    permission_classes = [IsAuthenticated, IsStudent]
    def get(self, request):
        return Response({"message": "Hello Student!"})

class FacultyOnlyView(views.APIView):
    permission_classes = [IsAuthenticated, IsFaculty]
    def get(self, request):
        return Response({"message": "Hello Faculty!"})

# ... Token Views (Unchanged) ...
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        from django.contrib.auth import authenticate
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        
        username = attrs.get('username')
        password = attrs.get('password')

        # 1. Try standard authentication (Username + Password)
        # This covers Faculty login (username) and Students who know their username
        user = authenticate(username=username, password=password)

        # 2. If failed, it might be a Student logging in with Email
        if not user and username and '@' in username:
            try:
                user_obj = User.objects.get(email=username)
                # Try authenticating with the looked-up username
                user = authenticate(username=user_obj.username, password=password)
            except User.DoesNotExist:
                # No user with this email
                pass

        if not user:
            raise AuthenticationFailed('No active account found with the given credentials')

        if not user.is_active:
            raise AuthenticationFailed('User account is disabled.')

        # If we are here, authentication succeeded using 'user' object
        # We need to manually construct the data because super().validate() 
        # normally does the auth itself using 'username' from attrs.
        # Since we might have switched users (email -> username), we should generate tokens manually
        # OR just update attrs['username'] to the correct one and call super().
        
        attrs['username'] = user.username
        return super().validate(attrs)

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def protected_route(request):
    return Response({
        "message": f"Welcome {request.user.username}, you are authenticated!",
        "role": getattr(request.user, "role", ""),
        "is_superuser": request.user.is_superuser,
        "first_name": request.user.first_name,
        "last_name": request.user.last_name
    })

@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
@parser_classes([MultiPartParser, FormParser])
def upload_face_images(request):
    """
    Multipart upload - legacy support.
    """
    return Response({"error": "Multipart upload deprecated in favor of web capture."}, status=400)

@api_view(["POST"])
@authentication_classes([JWTAuthentication])
@permission_classes([IsAuthenticated, IsFaculty])
def web_capture_upload(request):
    data = request.data
    # ... Validation logic ...
    email = data.get("email", "").strip()
    usn = data.get("usn", "").strip()
    
    if not email or not usn:
        return Response({"error": "Missing USN or Email"}, status=400)
    
    try:
        with transaction.atomic():
            username = email.lower()
            user, created = User.objects.get_or_create(
                username=username,defaults={"email": email, "role": "student"}
            )
            if created:
                user.set_password(usn)
                user.save()
            
            # Process
            count = _process_student_images(usn, data.get("images"), data, user)
            
        return Response({"message": "Student registered successfully", "images_saved": count})
    except Exception as e:
        logger.exception("Register error")
        return Response({"error": str(e)}, status=500)

# ... recognize_view ...
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def recognize_view(request):
    """
    Open-set recognition using Cosine Distance.
    """
    detector, recognizer = get_models()
    embeddings_db = get_stored_embeddings() # format: { usn: np.array([512]) } (mean embedding)
    
    image_data = request.data.get("image")
    if not image_data: return Response({"error": "No image"}, status=400)
    
    try:
        img = _decode_base64_to_cv2(image_data)
        if img is None: raise ValueError("Bad image")
        
        # Detect
        faces = detector.detect(img)
        logger.info(f"Faces detected: {len(faces)}")
        
        results = []
        for face in faces:
            # Align
            if len(face['kps']) == 5:
                aligned = detector.align_face(img, face['kps'])
            else:
                continue # Skip if alignment impossible
            
            # Embed
            emb = recognizer.get_embedding(aligned)
            if emb is None: continue
            
            # Match
            best_usn = "unknown"
            best_dist = 1.0
            
            for usn, stored_emb in embeddings_db.items():
                # Cosine distance = 1 - cosine_similarity
                # embeddings are L2 normalized, so similarity = dot product
                sim = np.dot(emb, stored_emb)
                dist = 1.0 - sim
                
                if dist < best_dist:
                    best_dist = dist
                    best_usn = usn
            
            # Threshold
            if best_dist > COSINE_THRESHOLD:
                label = "unknown"
            else:
                label = best_usn
                
            results.append({
                "usn": label,
                "confidence": 1.0 - best_dist, # pseudo-confidence
                "bbox": [int(x) for x in face['bbox']]
            })
            
        # For session logging, we usually take the most prominent face
        primary_match = results[0] if results else {"usn": "unknown"}
        
        return Response({
            "detected": len(results),
            "results": results,
            "primary": primary_match
        })

    except Exception as e:
        logger.exception("Recog error")
        return Response({"error": str(e)}, status=500)





#-----------------------
# End Attendance Session
# -----------------------
from datetime import datetime
from threading import Timer

#-----------------------
# Start Attendance Session
# -----------------------
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
def start_attendance(request):
    """
    Start an attendance session.
    Frontend POST JSON:
      { "period": "...", "class_strength": 30 }
    """
    period = request.data.get("period")
    class_strength = int(request.data.get("class_strength", 0))

    if not period:
        return Response({"error": "Missing period"}, status=400)

    try:
        session = AttendanceSession.objects.create(
            faculty=request.user,
            period=period,
            class_strength=class_strength,
            date=datetime.now().date(),
            started_at=datetime.now(),
            active=True
        )

        # ✅ Auto-stop after 15 minutes
        def auto_end():
            try:
                session.refresh_from_db()  # get latest from DB
                if session.active:
                    print(f"⏰ Auto-ending session {session.id} after 15 minutes")
                    # Ideally calling a service function, but for now calling usage of end_attendance logic 
                    # requires a request object or similar. Simpler to just mark inactive here.
                    session.active = False
                    session.ended_at = datetime.now()
                    session.save()
            except Exception as e:
                print("⚠️ Auto end failed:", e)

        Timer(15 * 60, auto_end).start()

        return Response({
            "message": f"Attendance session started for Period {period}",
            "session_id": session.id,
            "period": period,
            "start_time": session.started_at
        })
    except Exception as e:
        logger.exception("Start session error")
        return Response({"error": str(e)}, status=500)

@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
def end_attendance(request):
    """
    Ends an active attendance session.
    - Can be called manually by faculty
    - Or auto-called after 15 minutes (via start_attendance)
    - Marks all unrecognized students as Absent
    """
    session_id = request.data.get("session_id")
    if not session_id:
        return Response({"error": "Missing session_id"}, status=400)

    try:
        session = AttendanceSession.objects.get(id=session_id, active=True)
    except AttendanceSession.DoesNotExist:
        return Response({"error": "Invalid or inactive session"}, status=400)

    # ✅ Fetch all students
    all_students = Student.objects.all()

    # ✅ Get USNs already marked (Present/Absent)
    marked_usns = set(
        Attendance.objects.filter(
            date=session.date, period=session.period
        ).values_list("student__usn", flat=True)
    )

    absentees = []

    # ✅ Mark remaining students as Absent
    for student in all_students:
        if student.usn not in marked_usns:
            Attendance.objects.create(
                student=student,
                date=session.date,
                period=session.period,
                status="Absent"
            )
            absentees.append(student.usn)

            # Optional: log absentees externally
            try:
                full_name = f"{student.first_name} {student.last_name or ''}".strip()
                log_to_google_sheet(student.usn, full_name, session.period, "Absent")
            except Exception as e:
                print(f"⚠️ Failed logging {student.usn} to sheet:", e)

    # ✅ Close session
    session.active = False
    session.ended_at = datetime.now()
    session.save()

    return Response({
        "message": f"✅ Session {session.period} ended. Absentees logged.",
        "absentees": absentees,
        "count_absent": len(absentees),
        "count_total": all_students.count()
    })


# =========================
# Faculty Dashboard Stats
# =========================
from django.db.models import Count, Q
from datetime import timedelta

@api_view(["GET"])
@permission_classes([IsAuthenticated, IsFaculty])
def dashboard_stats(request):
    """
    Returns statistics for Faculty Dashboard:
    - Total students count
    - Today's attendance percentage
    - Weekly average attendance
    - Active attendance sessions
    - Weekly attendance trend (last 7 days)
    - Recent activity log
    """
    today = datetime.now().date()
    week_ago = today - timedelta(days=7)

    # Total Students
    total_students = Student.objects.count()

    # Students registered this month
    month_ago = today - timedelta(days=30)
    students_this_month = Student.objects.filter(
        user__date_joined__gte=month_ago
    ).count()

    # Today's Attendance
    today_present = Attendance.objects.filter(
        date=today,
        status="Present"
    ).values('student').distinct().count()

    today_percentage = round((today_present / total_students * 100), 0) if total_students > 0 else 0

    # Weekly Average Attendance
    weekly_attendance = Attendance.objects.filter(
        date__gte=week_ago,
        date__lte=today,
        status="Present"
    ).values('student').distinct().count()

    # Count total possible attendance slots in the week
    days_in_week = (today - week_ago).days + 1
    total_possible = total_students * days_in_week if days_in_week > 0 else 1
    weekly_avg = round((weekly_attendance / total_possible * 100), 0) if total_possible > 0 else 0

    # Active Sessions
    active_sessions = AttendanceSession.objects.filter(active=True).count()

    # Total Sessions Count
    total_sessions = AttendanceSession.objects.count()

    # Weekly Attendance Trend (last 7 days)
    weekly_trend = []
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

    for i in range(6, -1, -1):
        day_date = today - timedelta(days=i)
        day_present = Attendance.objects.filter(
            date=day_date,
            status="Present"
        ).values('student').distinct().count()

        percentage = round((day_present / total_students * 100), 0) if total_students > 0 else 0

        weekly_trend.append({
            "day": days[day_date.weekday()],
            "date": str(day_date),
            "percentage": int(percentage),
            "present": day_present,
            "total": total_students
        })

    # Recent Activity (last 10 activities)
    recent_activity = []

    # Recent student registrations
    recent_students = Student.objects.order_by('-user__date_joined')[:5]
    for student in recent_students:
        time_diff = datetime.now(student.user.date_joined.tzinfo) - student.user.date_joined
        recent_activity.append({
            "type": "registration",
            "action": f"New student registered: {student.first_name} {student.last_name or ''}",
            "time": _format_time_ago(time_diff),
            "timestamp": student.user.date_joined.isoformat()
        })

    # Recent attendance sessions
    recent_sessions = AttendanceSession.objects.order_by('-started_at')[:5]
    for session in recent_sessions:
        time_diff = datetime.now(session.started_at.tzinfo) - session.started_at
        status = "in progress" if session.active else "completed"
        recent_activity.append({
            "type": "attendance",
            "action": f"Attendance taken for Period {session.period} ({status})",
            "time": _format_time_ago(time_diff),
            "timestamp": session.started_at.isoformat()
        })

    # Sort by timestamp and limit to 10
    recent_activity.sort(key=lambda x: x['timestamp'], reverse=True)
    recent_activity = recent_activity[:10]

    return Response({
        "total_students": total_students,
        "students_this_month": students_this_month,
        "today_attendance": {
            "percentage": int(today_percentage),
            "present": today_present,
            "total": total_students
        },
        "weekly_average": {
            "percentage": int(weekly_avg),
            "present": weekly_attendance,
            "total": total_possible
        },
        "active_sessions": active_sessions,
        "total_sessions": total_sessions,
        "weekly_trend": weekly_trend,
        "recent_activity": recent_activity
    })


def _format_time_ago(time_diff):
    """Helper function to format timedelta into human-readable string"""
    seconds = int(time_diff.total_seconds())

    if seconds < 60:
        return "Just now"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} min ago" if minutes == 1 else f"{minutes} mins ago"
    elif seconds < 86400:
        hours = seconds // 3600
        return f"{hours} hour ago" if hours == 1 else f"{hours} hours ago"
    else:
        days = seconds // 86400
        return f"{days} day ago" if days == 1 else f"{days} days ago"


# =========================
# Student Dashboard API
# =========================
from django.db.models import Count, Q, Sum
from django.utils import timezone

@api_view(["GET"])
@permission_classes([IsAuthenticated, IsStudent])
def student_dashboard(request):
    """
    Returns student dashboard data:
    - Student profile information
    - Overall attendance statistics
    - Today's attendance
    - Weekly attendance trend
    - Recent attendance records
    - Monthly attendance summary
    """
    try:
        # Get student profile
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        return Response(
            {"error": "Student profile not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Get all attendance records for this student
    all_attendance = Attendance.objects.filter(student=student)
    
    # Overall statistics
    total_present = all_attendance.filter(status="Present").count()
    total_absent = all_attendance.filter(status="Absent").count()
    total_records = total_present + total_absent
    overall_percentage = round((total_present / total_records * 100), 1) if total_records > 0 else 0
    
    # Today's attendance
    today_attendance = all_attendance.filter(date=today)
    today_status = "Not marked"
    today_periods = []
    if today_attendance.exists():
        today_records = today_attendance.order_by('period')
        today_status = "Present" if today_records.filter(status="Present").exists() else "Absent"
        today_periods = [
            {
                "period": record.period,
                "status": record.status,
                "marked_at": record.marked_at.isoformat()
            }
            for record in today_records
        ]
    
    # Weekly attendance trend (last 7 days)
    weekly_trend = []
    for i in range(6, -1, -1):
        day_date = today - timedelta(days=i)
        day_attendance = all_attendance.filter(date=day_date)
        
        present_count = day_attendance.filter(status="Present").count()
        absent_count = day_attendance.filter(status="Absent").count()
        total_day = present_count + absent_count
        
        day_name = day_date.strftime("%A")
        day_short = day_date.strftime("%d %b")
        
        weekly_trend.append({
            "day": day_name,
            "date": str(day_date),
            "date_short": day_short,
            "present": present_count,
            "absent": absent_count,
            "total": total_day,
            "percentage": round((present_count / total_day * 100), 1) if total_day > 0 else 0
        })
    
    # Weekly statistics
    weekly_attendance = all_attendance.filter(date__gte=week_ago, date__lte=today)
    weekly_present = weekly_attendance.filter(status="Present").count()
    weekly_total = weekly_attendance.count()
    weekly_percentage = round((weekly_present / weekly_total * 100), 1) if weekly_total > 0 else 0
    
    # Monthly statistics
    monthly_attendance = all_attendance.filter(date__gte=month_ago, date__lte=today)
    monthly_present = monthly_attendance.filter(status="Present").count()
    monthly_total = monthly_attendance.count()
    monthly_percentage = round((monthly_present / monthly_total * 100), 1) if monthly_total > 0 else 0
    
    # Recent attendance records (last 20)
    recent_records = all_attendance.order_by('-date', '-marked_at')[:20]
    recent_attendance_list = [
        {
            "date": str(record.date),
            "date_formatted": record.date.strftime("%d %b %Y"),
            "day": record.date.strftime("%A"),
            "period": record.period,
            "status": record.status,
            "marked_at": record.marked_at.isoformat()
        }
        for record in recent_records
    ]
    
    # Attendance by period (overall)
    period_stats = {}
    for period in all_attendance.values_list('period', flat=True).distinct():
        period_attendance = all_attendance.filter(period=period)
        period_present = period_attendance.filter(status="Present").count()
        period_total = period_attendance.count()
        period_stats[period] = {
            "present": period_present,
            "total": period_total,
            "percentage": round((period_present / period_total * 100), 1) if period_total > 0 else 0
        }
    
    # Student profile data
    profile = {
        "usn": student.usn,
        "first_name": student.first_name,
        "last_name": student.last_name or "",
        "email": student.email or "",
        "phone": student.phone or "",
        "branch": student.branch or "",
        "semester": student.semester
    }
    
    return Response({
        "profile": profile,
        "overall_stats": {
            "total_present": total_present,
            "total_absent": total_absent,
            "total_records": total_records,
            "percentage": overall_percentage
        },
        "today": {
            "status": today_status,
            "periods": today_periods,
            "date": str(today)
        },
        "weekly_stats": {
            "present": weekly_present,
            "total": weekly_total,
            "percentage": weekly_percentage
        },
        "monthly_stats": {
            "present": monthly_present,
            "total": monthly_total,
            "percentage": monthly_percentage
        },
        "weekly_trend": weekly_trend,
        "recent_attendance": recent_attendance_list,
        "period_statistics": period_stats
    })


# =========================
# Faculty Attendance Records
# =========================
@api_view(["GET"])
@permission_classes([IsAuthenticated, IsFaculty])
def faculty_attendance_records(request):
    """
    Returns all attendance records for faculty dashboard with filtering options.
    Filters: name (student name), date, period
    """
    from django.db.models import Q
    from datetime import datetime
    
    # Get filter parameters
    name_filter = request.GET.get('name', '').strip()
    date_filter = request.GET.get('date', '').strip()
    period_filter = request.GET.get('period', '').strip()
    
    # Start with all attendance records
    attendance_queryset = Attendance.objects.select_related('student', 'student__user').all()
    
    # Apply filters
    if name_filter:
        # Filter by student name (first_name, last_name, or USN)
        attendance_queryset = attendance_queryset.filter(
            Q(student__first_name__icontains=name_filter) |
            Q(student__last_name__icontains=name_filter) |
            Q(student__usn__icontains=name_filter) |
            Q(student__email__icontains=name_filter)
        )
    
    if date_filter:
        try:
            # Try to parse date in YYYY-MM-DD format
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            attendance_queryset = attendance_queryset.filter(date=filter_date)
        except ValueError:
            # If date format is invalid, ignore the filter
            pass
    
    if period_filter:
        attendance_queryset = attendance_queryset.filter(period__iexact=period_filter)
    
    # Order by date (newest first), then by period
    attendance_queryset = attendance_queryset.order_by('-date', 'period', 'student__first_name')
    
    # Build response data
    attendance_list = []
    for record in attendance_queryset:
        student = record.student
        attendance_list.append({
            "id": record.id,
            "student_name": f"{student.first_name} {student.last_name or ''}".strip(),
            "usn": student.usn,
            "email": student.email or "",
            "date": str(record.date),
            "period": record.period,
            "status": record.status,
            "marked_at": record.marked_at.isoformat() if record.marked_at else None,
            "branch": student.branch or "",
            "semester": student.semester
        })
    
    # Get unique periods and dates for filter dropdowns
    all_periods = sorted(Attendance.objects.values_list('period', flat=True).distinct())
    all_dates = sorted(Attendance.objects.values_list('date', flat=True).distinct(), reverse=True)[:30]  # Last 30 dates
    
    return Response({
        "attendance_records": attendance_list,
        "total_records": len(attendance_list),
        "filters": {
            "name": name_filter,
            "date": date_filter,
            "period": period_filter
        },
        "available_periods": all_periods,
        "recent_dates": [str(d) for d in all_dates]
    })


# =========================
# Forgot Password (OTP)
# =========================
import random
from django.core.mail import send_mail
from django.utils import timezone
from .models import PasswordResetOTP

@api_view(["POST"])
@permission_classes([]) # Public endpoint
def send_otp(request):
    """
    1. Check if email exists in Student records.
    2. Generate OTP.
    3. Send Email.
    """
    email = request.data.get("email", "").strip().lower()
    if not email:
        return Response({"error": "Email is required"}, status=400)

    # Check if student exists
    if not Student.objects.filter(email=email).exists():
        return Response({"error": "No student found with this email."}, status=404)

    # Generate OTP
    otp = f"{random.randint(100000, 999999)}"
    
    # Save to DB (Delete old OTPs for this email first)
    PasswordResetOTP.objects.filter(email=email).delete()
    
    PasswordResetOTP.objects.create(
        email=email,
        otp=otp,
        expires_at=timezone.now() + timezone.timedelta(minutes=10) # 10 min validity
    )

    # Send Email
    try:
        send_mail(
            subject="Password Reset OTP - Smart Attendance System",
            message=f"Your OTP for password reset is: {otp}\n\nIt expires in 10 minutes.",
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[email],
            fail_silently=False,
        )
        return Response({"message": "OTP sent to your email."})
    except Exception as e:
        logger.error(f"Email send failed: {e}")
        return Response({"error": "Failed to send email. Check server logs."}, status=500)


@api_view(["POST"])
@permission_classes([])
def verify_otp(request):
    """
    Verify if OTP matches and is valid.
    """
    email = request.data.get("email", "").strip().lower()
    otp = request.data.get("otp", "").strip()

    if not email or not otp:
        return Response({"error": "Email and OTP required"}, status=400)

    try:
        record = PasswordResetOTP.objects.filter(email=email).latest('created_at')
        if record.otp == otp and record.is_valid():
            return Response({"message": "OTP Verified"})
        else:
            return Response({"error": "Invalid or expired OTP"}, status=400)
    except PasswordResetOTP.DoesNotExist:
        return Response({"error": "Invalid OTP request"}, status=400)


@api_view(["POST"])
@permission_classes([])
def reset_password(request):
    """
    Reset password using verified OTP.
    """
    email = request.data.get("email", "").strip().lower()
    otp = request.data.get("otp", "").strip()
    new_password = request.data.get("new_password", "").strip()

    if not email or not otp or not new_password:
        return Response({"error": "Missing fields"}, status=400)

    # Verify OTP again to be safe
    try:
        record = PasswordResetOTP.objects.filter(email=email).latest('created_at')
        if not (record.otp == otp and record.is_valid()):
             return Response({"error": "Invalid or expired OTP"}, status=400)
    except PasswordResetOTP.DoesNotExist:
        return Response({"error": "Invalid OTP request"}, status=400)

    # Reset Password
    try:
        student = Student.objects.get(email=email)
        user = student.user
        user.set_password(new_password)
        user.save()

        # Clean up OTP
        record.delete()

        return Response({"message": "Password reset successfully. You can now login."})
    except Student.DoesNotExist:
        return Response({"error": "Student not found"}, status=404)

