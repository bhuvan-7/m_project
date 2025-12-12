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

# === Extra libs for recognition / sheets ===
import cv2
from datetime import date, datetime
from django.http import JsonResponse
from keras_facenet import FaceNet

# Google Sheets
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials

logger = logging.getLogger(__name__)
User = get_user_model()

# Load FaceNet model once
embedder = FaceNet()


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
from mtcnn import MTCNN
from django.conf import settings
from .models import Student
from .utils import _save_base64_image, _decode_base64_to_cv2
from .folders import _ensure_student_folder  

import os, cv2
from mtcnn import MTCNN

detector = MTCNN()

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

        faces = detector.detect_faces(img)
        if faces:
            x, y, w, h = faces[0]["box"]
            x, y = max(0, x), max(0, y)
            if w <= 0 or h <= 0:
                print(f"⚠️ Invalid face box for image {idx}, skipping.")
                continue

            face = img[y:y+h, x:x+w]
            if face.size == 0:
                print(f"⚠️ Empty crop for image {idx}, skipping.")
                continue

            face_resized = cv2.resize(face, (160, 160))
            cv2.imwrite(save_path, face_resized)
            saved_paths.append(save_path)
        else:
            print(f"⚠️ No face detected for image {idx}, skipping.")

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
    generate_embeddings(original_dir, usn)
    generate_embeddings(augmented_dir, usn)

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
            username = data["usn"].strip().lower()
            email = data.get("email", "").strip()
            first_name = data.get("first_name", "")
            last_name = data.get("last_name", "")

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
                user.set_password(data["usn"])  # default password = USN
                user.save()

            # Process student images (now crops only face 160x160)
            count = _process_student_images(data["usn"].strip(), images, data, user)

        return Response({
            "message": "✅ Student registered successfully (faces cropped to 160x160)",
            "images_saved": count,
            "username": username,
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
    files = request.FILES.getlist("images")
    if not usn or not files:
        return Response({"error": "Missing USN or images"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        images_b64 = [base64.b64encode(file.read()).decode() for file in files]
        with transaction.atomic():
            user, _ = User.objects.get_or_create(username=usn, defaults={"role": "student"})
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

# Load FaceNet once (classifier loads lazily)
embedder = FaceNet()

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
from mtcnn import MTCNN

from .models import Student, Attendance
from core.embeddings import get_embedding, _get_embedder

# 🔹 Paths to stored models — match embeddings.py
EMB_DIR = Path(settings.MEDIA_ROOT) / "embeddings"
CLASSIFIER_PATH = EMB_DIR / "classifier.pkl"
LABEL_ENCODER_PATH = EMB_DIR / "label_encoder.pkl"

# Embedder + face detector
embedder = _get_embedder()
detector = MTCNN()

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
    Multi-face recognition using FaceNet embeddings + KNN/SVC.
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

        # --- Detect faces ---
        detections = detector.detect_faces(frame)
        print(f"🧑 Faces detected: {len(detections)}")

        faces_data, recognized_students = [], []
        recognized_usns = set()

        for face in detections:
            try:
                x, y, w, h = [int(v) for v in face.get("box", [0, 0, 0, 0])]
                x, y = max(0, x), max(0, y)
                x2, y2 = min(x + w, frame_w - 1), min(y + h, frame_h - 1)
                if x2 <= x or y2 <= y:
                    continue

                face_img = frame[y:y2, x:x2]
                if face_img.size == 0:
                    continue

                # --- Preprocess for FaceNet ---
                face_rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)
                face_resized = cv2.resize(face_rgb, (160, 160))
                # get_embedding already returns L2-normalized embeddings
                emb = get_embedding(face_resized).reshape(1, -1).astype("float32")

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

                        if not Attendance.objects.filter(
                            student=student, date=datetime.now().date(), period=period
                        ).exists():
                            Attendance.objects.create(
                                student=student, date=datetime.now().date(),
                                period=period, status="Present"
                            )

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
