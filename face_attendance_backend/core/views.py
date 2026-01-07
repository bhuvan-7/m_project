import os
import base64
import logging
import pickle
import numpy as np
from io import BytesIO
from PIL import Image

from django.conf import settings
from django.db import transaction
from django.contrib.auth import get_user_model

from rest_framework.decorators import (
    api_view, permission_classes, parser_classes, authentication_classes
)
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status, views

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.permissions import IsStudent, IsFaculty

# === Models ===
from .models import Student, Attendance, AttendanceSession

# === Extra libs for recognition / sheets ===
import cv2
from datetime import date, datetime
from django.http import JsonResponse
from django.core.cache import cache
from django.core.mail import send_mail

# Google Sheets
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials

logger = logging.getLogger(__name__)
User = get_user_model()

# ArcFace (ONNX) is used instead of FaceNet


# =========================
# Helpers (files/folders)
# =========================
import shutil
import os
from django.conf import settings

def _ensure_student_folder(usn: str):
    base_dir = os.path.join(settings.MEDIA_ROOT, "student_faces", usn)
    original_dir = os.path.join(base_dir, "original")
    augmented_dir = os.path.join(base_dir, "augmented")

    # 🔥 Delete old folders if they exist
    if os.path.exists(original_dir):
        shutil.rmtree(original_dir)
    if os.path.exists(augmented_dir):
        shutil.rmtree(augmented_dir)

    os.makedirs(original_dir, exist_ok=True)
    os.makedirs(augmented_dir, exist_ok=True)

    return original_dir, augmented_dir


def _save_base64_image(b64string: str, path: str):
    # Accepts "data:image/jpeg;base64,AAAA..." OR raw base64 "AAAA..."
    b64data = b64string.split(",", 1)[1] if "," in b64string else b64string
    img_bytes = base64.b64decode(b64data)
    img = Image.open(BytesIO(img_bytes)).convert("RGB")
    img.save(path, format="JPEG", quality=95)
    return path

import os
import cv2
from django.conf import settings
from .models import Student
from .utils import _save_base64_image, _decode_base64_to_cv2
from .folders import _ensure_student_folder

# Use DeepFace for alignment/background removal during registration
from .deepface_handler import get_deepface_handler
_deepface = get_deepface_handler()


@api_view(["POST"])
@permission_classes([AllowAny])
def send_otp(request):
    """Send a 6-digit OTP to the user's email for password reset."""
    email = request.data.get("email")
    if not email:
        return Response({"error": "Email required"}, status=400)
    try:
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            return Response({"error": "No user with that email"}, status=404)

        import random
        code = f"{random.randint(0, 999999):06d}"
        cache_key = f"pwd_reset_code_{email}"
        cache.set(cache_key, code, timeout=300)  # 5 minutes

        # Try send email if configured; otherwise log
        subject = "Your password reset OTP"
        message = f"Your OTP is: {code}. It is valid for 5 minutes."
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None)
        try:
            if from_email:
                send_mail(subject, message, from_email, [email], fail_silently=False)
            else:
                logger.info("OTP for %s: %s", email, code)
        except Exception as e:
            logger.warning(f"Failed to send OTP email: {e}")

        return Response({"message": "OTP sent"})
    except Exception as e:
        logger.exception("send_otp failed")
        return Response({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([AllowAny])
def verify_otp(request):
    email = request.data.get("email")
    otp = request.data.get("otp")
    if not email or not otp:
        return Response({"error": "Email and otp required"}, status=400)
    cache_key = f"pwd_reset_code_{email}"
    stored = cache.get(cache_key)
    if stored is None:
        return Response({"error": "OTP expired or not found"}, status=400)
    if str(stored) != str(otp).zfill(6):
        return Response({"error": "Invalid OTP"}, status=400)
    # mark verified
    cache.set(f"pwd_reset_verified_{email}", True, timeout=300)
    cache.delete(cache_key)
    return Response({"message": "OTP verified"})


@api_view(["POST"])
@permission_classes([AllowAny])
def reset_password(request):
    email = request.data.get("email")
    new_password = request.data.get("new_password")
    if not email or not new_password:
        return Response({"error": "Email and new_password required"}, status=400)
    verified = cache.get(f"pwd_reset_verified_{email}")
    if not verified:
        return Response({"error": "OTP not verified"}, status=400)
    user = User.objects.filter(email__iexact=email).first()
    if not user:
        return Response({"error": "User not found"}, status=404)
    try:
        user.set_password(new_password)
        user.save()
        cache.delete(f"pwd_reset_verified_{email}")
        return Response({"message": "Password reset successful"})
    except Exception as e:
        logger.exception("reset_password failed")
        return Response({"error": str(e)}, status=500)

def _process_student_images(usn, images, student_data, user):
    """
    Handles student image saving, cropping, augmentation, and embedding generation.
    Ensures at least 3 valid face images before proceeding.
    """
    original_dir, augmented_dir = _ensure_student_folder(usn)
    saved_paths = []

    for idx, b64 in enumerate(images, start=1):
        save_path = os.path.join(original_dir, f"{usn}_orig_{idx}.jpg")
        img = _decode_base64_to_cv2(b64)

        if img is None or img.size == 0:
            print(f"⚠️ Skipping image {idx}: failed to decode.")
            continue

        # Use DeepFace to detect, align and (optionally) remove background
        aligned = _deepface.get_aligned_face(img)
        if aligned is None:
            print(f"⚠️ DeepFace failed to detect/aligned for image {idx}, skipping.")
            continue

        # Normalize to ArcFace expected size 112x112 (center-crop then resize)
        def normalize_face(face_bgr, target=112):
            h, w = face_bgr.shape[:2]
            side = min(h, w)
            cx, cy = w // 2, h // 2
            x1 = max(0, cx - side // 2)
            y1 = max(0, cy - side // 2)
            crop = face_bgr[y1:y1+side, x1:x1+side]
            interp = cv2.INTER_CUBIC if side < target else cv2.INTER_LINEAR
            try:
                return cv2.resize(crop, (target, target), interpolation=interp)
            except Exception:
                return cv2.resize(crop, (target, target))

        face_bgr = normalize_face(aligned, target=112)

        # Save as JPEG (convert BGR->RGB for correct colors)
        face_rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
        from PIL import Image as PILImage
        PILImage.fromarray(face_rgb).save(save_path, format='JPEG', quality=95)
        saved_paths.append(save_path)

    # 🚨 Require at least 3 clear face images
    if len(saved_paths) < 3:
        print(f"❌ Too few valid images for {usn}. Require at least 3 clear faces.")
        return 0

    # Save / update student record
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

    # Augment + generate embeddings
    from .augment import augment_images
    augment_images(original_dir, augmented_dir, num_augmented=50)

    from .embeddings import generate_embeddings
    # generate_embeddings expects the student root folder (contains 'original' and 'augmented')
    student_root = os.path.dirname(original_dir)
    res_orig = generate_embeddings(student_root, usn)
    res_aug = {}  # already covered by single generate_embeddings call above
    logger.info("generate_embeddings results for %s: original=%s augmented=%s", usn, res_orig, res_aug)
    print(f"[INFO] Embeddings generated for {usn}: original={res_orig}, augmented={res_aug}")

    return len(saved_paths)


def _decode_base64_to_cv2(b64_string):
    """Convert base64 (with or without data URI prefix) → cv2 BGR image."""
    import base64, re
    import numpy as np
    import cv2

    # 🧹 Remove prefix like "data:image/jpeg;base64,"
    if "," in b64_string:
        b64_string = b64_string.split(",")[1]

    try:
        imgdata = base64.b64decode(b64_string)
        nparr = np.frombuffer(imgdata, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None:
            raise ValueError("cv2.imdecode returned None → corrupted data.")

        return img
    except Exception as e:
        print(f"[ERROR] Failed to decode base64: {e}")
        return None


# =========================
# Classifier lazy-loader
# =========================
_classifier_cache = None
_label_encoder_cache = None

def get_classifier():
    """
    Lazy-load classifier + label encoder ONCE.
    Files are expected in MEDIA_ROOT/embeddings/.
    """
    global _classifier_cache, _label_encoder_cache

    if _classifier_cache is None or _label_encoder_cache is None:
        embeddings_dir = os.path.join(settings.MEDIA_ROOT, "embeddings")
        classifier_path = os.path.join(embeddings_dir, "classifier.pkl")
        encoder_path = os.path.join(embeddings_dir, "label_encoder.pkl")

        if not os.path.exists(classifier_path) or not os.path.exists(encoder_path):
            raise FileNotFoundError(
                "Classifier or label encoder file not found in MEDIA_ROOT/embeddings/. Train/export them first."
            )

        with open(classifier_path, "rb") as f:
            _classifier_cache = pickle.load(f)
        with open(encoder_path, "rb") as f:
            _label_encoder_cache = pickle.load(f)

    return _classifier_cache, _label_encoder_cache

# =========================
# API root
# =========================
@api_view(["GET"])
def api_root(request):
    return Response({"message": "API is working!"})

# =========================
# JWT customization
# =========================
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        """
        Custom validation to support email-based login for students.
        - If username looks like an email, try to find student by email
        - Also supports USN as username for backward compatibility
        - Password should be their USN for students
        """
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        from django.contrib.auth import authenticate
        
        username = attrs.get('username')
        password = attrs.get('password')
        
        # Check if username is an email (contains @) - handle student login
        if '@' in username:
            user = None
            student = None
            
            # Try username first (since email is now username for students)
            try:
                user = User.objects.get(username__iexact=username, role="student")
                try:
                    student = user.student_profile
                except Student.DoesNotExist:
                    raise AuthenticationFailed("Student profile not found")
            except User.DoesNotExist:
                # Not found by username, try by email but filter for students ONLY
                # Use filter().first() to avoid MultipleObjectsReturned when email matches multiple users
                user = User.objects.filter(email__iexact=username, role="student").first()
                
                if user:
                    try:
                        student = user.student_profile
                    except Student.DoesNotExist:
                        raise AuthenticationFailed("Student profile not found")
                else:
                    # Try Student model as last resort
                    # Use filter().first() to avoid MultipleObjectsReturned
                    student = Student.objects.filter(email__iexact=username).first()
                    if student:
                        user = student.user
                    else:
                        raise AuthenticationFailed("No student found with this email")
            
            # Verify password
            if not user or not student:
                raise AuthenticationFailed("Invalid authentication data")
            
            # Check password against USN or stored password
            password_valid = False
            if password == student.usn:
                password_valid = True
                # Update password hash if needed
                if not user.check_password(password):
                    user.set_password(password)
                    user.save()
            elif user.check_password(password):
                password_valid = True
            
            if not password_valid:
                raise AuthenticationFailed("Invalid email or password")
            
            # Replace username in attrs with actual username for parent validation
            # This ensures parent validate() uses the correct username (not email)
            attrs['username'] = user.username
            
        else:
            # Not an email - could be USN or regular username
            # Try to find by username
            try:
                user = User.objects.get(username__iexact=username)
                if user.role == "student":
                    # It's a student - verify USN password
                    try:
                        student = user.student_profile
                        if password == student.usn:
                            # Password is USN - update if needed
                            if not user.check_password(password):
                                user.set_password(password)
                                user.save()
                        elif not user.check_password(password):
                            raise AuthenticationFailed("Invalid username or password")
                    except Student.DoesNotExist:
                        # User exists but no student profile - allow normal auth
                        pass
            except User.DoesNotExist:
                # User not found - let parent handle the error
                pass
        
        # Continue with parent validation (will authenticate using username from attrs)
        return super().validate(attrs)
    
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["role"] = getattr(user, "role", "")
        return token

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

# =========================
# Protected route
# =========================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def protected_route(request):
    return Response({
        "message": f"Welcome {request.user.username}, you are authenticated!",
        "role": getattr(request.user, "role", ""),
        "first_name": request.user.first_name,
        "last_name": request.user.last_name
    })

# =========================
# Role-based views
# =========================
class StudentOnlyView(views.APIView):
    permission_classes = [IsAuthenticated, IsStudent]
    def get(self, request):
        return Response({"message": "Hello Student!"})

class FacultyOnlyView(views.APIView):
    permission_classes = [IsAuthenticated, IsFaculty]
    def get(self, request):
        return Response({"message": "Hello Faculty!"})

# =========================
# Web capture upload
# =========================
@api_view(["POST"])
@authentication_classes([JWTAuthentication])
@permission_classes([IsAuthenticated, IsFaculty])
def web_capture_upload(request):
    data = request.data
    required_fields = ["first_name", "last_name", "usn", "phone", "email"]
    if any(not data.get(f) for f in required_fields):
        return Response({"error": "Missing required student details."},
                        status=status.HTTP_400_BAD_REQUEST)

    images = data.get("images") or ([data["image"]] if data.get("image") else None)
    if not images:
        return Response({"error": "No image(s) provided."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            email = data.get("email", "").strip()
            usn = data["usn"].strip()
            first_name = data.get("first_name", "")
            last_name = data.get("last_name", "")
            
            if not email:
                return Response({"error": "Email is required for student registration."},
                                status=status.HTTP_400_BAD_REQUEST)

            # Use email as username for students
            username = email.lower()

            # Create or get User
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "role": "student",
                },
            )
            if created:
                user.set_password(usn)  # default password = USN
                user.save()
            else:
                # Update email if user exists but email changed
                if user.email != email:
                    user.email = email
                    user.save()

            # Process student images (now crops only face 160x160)
            count = _process_student_images(usn, images, data, user)

        return Response({
            "message": "✅ Student registered successfully (faces cropped to 160x160)",
            "images_saved": count,
            "username": email,  # Return email as username
            "password": "USN (default)",
        })

    except Exception as e:
        logger.exception("Error processing student images")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# =========================
# Multipart upload (legacy)
# =========================
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
@parser_classes([MultiPartParser, FormParser])
def upload_face_images(request):
    usn = request.data.get("usn")
    email = request.data.get("email", "").strip()
    files = request.FILES.getlist("images")
    if not usn or not files:
        return Response({"error": "Missing USN or images"}, status=status.HTTP_400_BAD_REQUEST)
    
    if not email:
        return Response({"error": "Email is required for student registration"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        images_b64 = [base64.b64encode(file.read()).decode() for file in files]
        with transaction.atomic():
            # Use email as username
            username = email.lower()
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "role": "student",
                    "first_name": request.data.get("first_name", ""),
                    "last_name": request.data.get("last_name", ""),
                }
            )
            if created:
                user.set_password(usn)  # Password is USN
                user.save()
            count = _process_student_images(usn.strip(), images_b64, request.data, user)
        return Response({"message": "Student registered successfully", "images_saved": count})
    except Exception as e:
        logger.exception("Error in multipart upload")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# =========================
# Face Recognition (single)
# =========================
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
def recognize_face(request):
    """
    Single-image recognition endpoint used for ad-hoc testing.
    Accepts request.data['image'] as either raw base64 or data-url.
    Returns { predicted: usn, name, confidence } or predicted="unknown".
    """
    image_b64 = request.data.get("image")
    uploaded_file = request.FILES.get("image")

    if not image_b64 and not uploaded_file:
        return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)

    img_bytes = None
    if image_b64:
        try:
            b64data = image_b64.split(",", 1)[1] if "," in image_b64 else image_b64
            img_bytes = base64.b64decode(b64data)
        except Exception:
            return Response({"error": "Invalid base64 image"}, status=status.HTTP_400_BAD_REQUEST)
    else:
        img_bytes = uploaded_file.read()

    img = Image.open(BytesIO(img_bytes)).convert("RGB")

    try:
        from .embeddings import get_embedding_for_image
        embedding = get_embedding_for_image(img)  # shape (1, 512)

        clf, le = get_classifier()  # lazy load
        pred = clf.predict(embedding)
        confidence = float(np.max(clf.predict_proba(embedding)))

        if confidence < 0.6:
            return Response({"predicted": "unknown", "confidence": confidence})

        prediction = le.inverse_transform(pred)[0]
        # Try find student object for name display
        try:
            student = Student.objects.get(usn=prediction)
            name = f"{student.first_name} {student.last_name or ''}".strip()
        except Student.DoesNotExist:
            name = prediction

        return Response({"predicted": prediction, "name": name, "confidence": confidence})

    except FileNotFoundError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.exception("Error during recognition")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# =========================
# Face Recognition (session)
# =========================

# Load ArcFace embedder once (classifier loads lazily)
from .arcface_embedder import ArcFaceEmbedder
embedder = ArcFaceEmbedder()

# Google Sheets settings
SHEET_ID = "your_google_sheet_id"
SHEET_RANGE = "Attendance!A:E"
SERVICE_ACCOUNT_FILE = os.path.join(settings.BASE_DIR, "creds.json")

def log_to_google_sheet(usn, name, period, status="Present"):
    """
    Append a row to Google Sheet. If creds or API call fails,
    log the error but do NOT crash the request.
    """
    try:
        creds = Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/spreadsheets"],
        )
        service = build("sheets", "v4", credentials=creds)
        sheet = service.spreadsheets()

        values = [[str(date.today()), period, usn, name, status]]
        body = {"values": values}
        sheet.values().append(
            spreadsheetId=SHEET_ID,
            range=SHEET_RANGE,
            valueInputOption="USER_ENTERED",
            body=body,
        ).execute()
    except Exception as e:
        logger.error(f"Sheets logging failed: {e}")

# -----------------------
# Start Attendance Session
# -----------------------
from threading import Timer
from datetime import datetime

@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFaculty])
def start_attendance(request):
    """
    Start an attendance session.
    Frontend POST JSON:
      { "period": "...", "class_strength": 30 }
    Returns: { "message": "...", "session_id": <id> }
    """
    period = request.data.get("period")
    class_strength = int(request.data.get("class_strength", 0))

    if not period:
        return Response({"error": "Missing period"}, status=400)

    # ✅ Create session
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
                fake_request = type("req", (), {"data": {"session_id": session.id}})()
                end_attendance(fake_request)
        except Exception as e:
            print("⚠️ Auto end failed:", e)

    Timer(15 * 60, auto_end).start()

    return Response({
        "message": f"Attendance session started for Period {period}",
        "session_id": session.id,
        "period": period,
        "start_time": session.started_at
    })

import base64
import cv2
import numpy as np
from datetime import datetime
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.conf import settings
from pathlib import Path
import pickle

from .models import Student, Attendance
from core.embeddings import _get_embedder

# 🔹 Paths to stored models — match embeddings.py
EMB_DIR = Path(settings.MEDIA_ROOT) / "embeddings"
CLASSIFIER_PATH = EMB_DIR / "classifier.pkl"
LABEL_ENCODER_PATH = EMB_DIR / "label_encoder.pkl"

# Embedder (ArcFace embedder used by helper functions)
embedder = _get_embedder()

# Globals for lazy loading
_classifier = None
_label_encoder = None

# Confidence threshold for marking unknown

def _load_models():
    """Lazy-load classifier and label encoder from disk."""
    global _classifier, _label_encoder
    if _classifier is None or _label_encoder is None:
        if not CLASSIFIER_PATH.exists() or not LABEL_ENCODER_PATH.exists():
            raise FileNotFoundError(
                "Classifier/Label encoder not found. Please run registration or rebuild embeddings."
            )
        with open(CLASSIFIER_PATH, "rb") as f:
            _classifier = pickle.load(f)
        with open(LABEL_ENCODER_PATH, "rb") as f:
            _label_encoder = pickle.load(f)
    return _classifier, _label_encoder


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def recognize_view(request):
    """
    Multi-face recognition using ArcFace embeddings + KNN/SVC.
    - Accepts base64 image
    - Detects faces
    - Predicts USN with probability
    - Logs attendance if confidence >= threshold
    """
    try:
        classifier, label_encoder = get_classifier()
    except Exception as e:
        return Response({"error": f"Model load error: {e}"}, status=500)

    image_data = request.data.get("image")
    period = request.data.get("period")
    if not image_data:
        return Response({"error": "No image provided"}, status=400)

    try:
        # --- Decode base64 frame ---
        img_bytes = base64.b64decode(image_data)
        frame = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Invalid frame data")
        frame_h, frame_w = frame.shape[:2]

        # --- Detect + embed using ArcFace analyzer (local ONNX models) ---
        from .face_analyzer import get_analyzer
        analyzer = get_analyzer()
        analyzer_results = analyzer.get(frame)
        print(f"🧑 Faces detected: {len(analyzer_results)}")

        faces_data, recognized_students = [], []
        recognized_usns = set()

        # Cache already marked students for this date/period to avoid per-face DB queries
        already_marked_usns = set(
            Attendance.objects.filter(
                date=datetime.now().date(), period=period
            ).values_list("student__usn", flat=True)
        )

        for f_obj in analyzer_results:
            try:
                # f_obj.bbox is [x1, y1, x2, y2]
                x1, y1, x2, y2 = [int(v) for v in f_obj.bbox]
                x, y, w, h = x1, y1, x2 - x1, y2 - y1
                if w <= 0 or h <= 0:
                    continue

                emb = f_obj.embedding.reshape(1, -1).astype("float32")

                # --- Prediction ---
                usn_pred, confidence, second_conf = "unknown", 0.0, 0.0
                predicted_usn = None
                
                # For normalized embeddings, euclidean distance in embedding space
                try:
                    if hasattr(classifier, "kneighbors"):  # KNN classifier
                        # Get k nearest neighbors using euclidean distance
                        k = min(5, getattr(classifier, 'n_neighbors', 3))
                        distances, indices = classifier.kneighbors(emb, n_neighbors=k)
                        distances = distances[0]  # euclidean distances
                        indices_flat = indices[0]

                        # Debug: show neighbor sample indices and distances
                        print(f"[DEBUG] kneighbors indices={indices_flat}, distances={distances}")

                        # If classifier exposes predict_proba, prefer it (SVC with prob or similar)
                        if hasattr(classifier, 'predict_proba'):
                            probs = classifier.predict_proba(emb)[0]
                            best_enc = int(np.argmax(probs))
                            second_enc = int(np.argsort(probs)[-2]) if len(probs) > 1 else best_enc
                            confidence = float(probs[best_enc])
                            second_conf = float(probs[second_enc])
                            predicted_usn = label_encoder.classes_[best_enc]
                            print(f"[DEBUG] predict_proba used. best_enc={best_enc}, label={predicted_usn}, conf={confidence}, probs_head={probs[:5]}")
                        else:
                            # Convert euclidean distances to similarities and aggregate per-class
                            similarities = np.exp(-distances)
                            # classifier._y holds the encoded label for each training sample (scikit-learn KNN)
                            if hasattr(classifier, '_y'):
                                neigh_enc = classifier._y[indices_flat]
                                print(f"[DEBUG] neighbor encoded labels: {neigh_enc}")
                                class_scores = {}
                                for enc, sim in zip(neigh_enc, similarities):
                                    class_scores[enc] = class_scores.get(enc, 0.0) + float(sim)

                                # Sort classes by aggregated score
                                sorted_scores = sorted(class_scores.items(), key=lambda x: x[1], reverse=True)
                                best_enc = sorted_scores[0][0]
                                second_enc = sorted_scores[1][0] if len(sorted_scores) > 1 else best_enc
                                total_score = sum(v for _, v in sorted_scores) or 1.0
                                confidence = float(sorted_scores[0][1] / total_score)
                                second_conf = float(sorted_scores[1][1] / total_score) if len(sorted_scores) > 1 else 0.0
                                predicted_usn = label_encoder.classes_[best_enc]
                                print(f"[DEBUG] aggregated class_scores={class_scores}, best_enc={best_enc}, label={predicted_usn}")
                        # Additional debug: show classifier and label encoder mappings
                        try:
                            cls_map = getattr(classifier, 'classes_', None)
                            print(f"[DEBUG] classifier.classes_={cls_map}, label_encoder.classes_={label_encoder.classes_}")
                        except Exception:
                            pass

                        # If we still don't have a predicted_usn (no predict_proba and no _y aggregation),
                        # use the classifier.predict() fallback to get an encoded label.
                        if predicted_usn is None:
                            try:
                                pred_enc = int(classifier.predict(emb)[0])
                                predicted_usn = label_encoder.classes_[pred_enc]
                                confidence = float(np.exp(-distances[0]))
                                second_conf = float(np.exp(-distances[1])) if len(distances) > 1 else 0.0
                                print(f"[DEBUG] Fallback predict used. pred_enc={pred_enc}, label={predicted_usn}, conf_approx={confidence}")
                            except Exception:
                                # leave predicted_usn as None and confidence as-is
                                pass

                        # Require confident match with clear separation from second-best
                        # Loosened thresholds to reduce false negatives observed in tests
                        UNKNOWN_THRESHOLD = 0.60
                        MARGIN = 0.05

                        accepted = False
                        print(f"[DEBUG] Before acceptance check: predicted_usn={predicted_usn}, confidence={confidence}, second_conf={second_conf}")
                        if confidence >= UNKNOWN_THRESHOLD and (confidence - second_conf) >= MARGIN:
                            usn_pred = predicted_usn
                            accepted = True

                        print(f"🎯 KNN Pred={predicted_usn}, conf={confidence:.3f}, second={second_conf:.3f}, accepted={accepted}")
                    
                    # Fallback: use predict_proba if available (for SVC with probability=True)
                    elif hasattr(classifier, "predict_proba"):
                        probs = classifier.predict_proba(emb)[0]
                        best_idx = int(np.argmax(probs))
                        second_idx = int(np.argsort(probs)[-2]) if len(probs) > 1 else best_idx

                        confidence = float(probs[best_idx])
                        second_conf = float(probs[second_idx])
                        predicted_usn = label_encoder.classes_[best_idx]

                        UNKNOWN_THRESHOLD = 0.5
                        MARGIN = 0.1

                        if confidence >= UNKNOWN_THRESHOLD and (confidence - second_conf) >= MARGIN:
                            usn_pred = predicted_usn

                        print(f"📊 SVC Pred={predicted_usn}, conf={confidence:.3f}, "
                              f"second={second_conf:.3f}, margin={confidence - second_conf:.3f}, "
                              f"accepted={usn_pred != 'unknown'}")
                    
                    else:
                        # Last resort: simple prediction without confidence
                        pred_label_enc = classifier.predict(emb)[0]
                        usn_pred = label_encoder.inverse_transform([pred_label_enc])[0]
                        confidence = 0.85
                        print(f"✓ Simple Pred={usn_pred}, conf={confidence:.3f}")
                        
                except Exception as pred_err:
                    print(f"⚠️ Prediction failed: {pred_err}")
                    import traceback
                    traceback.print_exc()
                    confidence = 0.0

                # --- Map to student + log attendance ---
                student_name = "Unknown"
                # If we have a predicted USN (passed thresholds) keep it in the response
                # but only log attendance when the corresponding Student exists in the DB.
                if usn_pred != "unknown":
                    try:
                        student = Student.objects.get(usn=usn_pred)
                        student_name = f"{student.first_name} {student.last_name or ''}".strip()

                        if usn_pred not in already_marked_usns:
                            Attendance.objects.create(
                                student=student, date=datetime.now().date(),
                                period=period, status="Present"
                            )
                            already_marked_usns.add(usn_pred)

                        recognized_usns.add(usn_pred)
                        recognized_students.append({
                            "usn": usn_pred,
                            "name": student_name,
                            "status": "Present",
                            "confidence": round(confidence, 3)
                        })
                    except Student.DoesNotExist:
                        # Keep the predicted USN in the response but don't create attendance
                        # Student record is missing; return name as Unknown and don't mark present.
                        recognized_students.append({
                            "usn": usn_pred,
                            "name": "Unknown",
                            "status": "NotLogged",
                            "confidence": round(confidence, 3)
                        })

                faces_data.append({
                    "x": x, "y": y, "w": w, "h": h,
                    "usn": usn_pred,
                    "name": student_name,
                    "confidence": round(confidence, 3),
                    "color": "green" if usn_pred != "unknown" else "red"
                })

            except Exception as fe:
                print("⚠️ Face loop error:", fe)
                continue

        return Response({
            "students": recognized_students,
            "period": period,
            "count_present": len(recognized_usns),
            "faces": faces_data,
            "frame_w": frame_w, "frame_h": frame_h
        })

    except Exception as e:
        print("❌ Error in recognize_view:", e)
        return Response({"error": str(e)}, status=500)



#-----------------------
# End Attendance Session
# -----------------------
from datetime import datetime
from threading import Timer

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
