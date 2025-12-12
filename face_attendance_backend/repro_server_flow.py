import os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE','face_attendance_backend.settings')
import django
django.setup()

import base64
from pathlib import Path
import cv2
import numpy as np
from mtcnn import MTCNN
from PIL import Image
from django.conf import settings
from core.embeddings import get_embedding
import pickle

EMB_DIR = Path(settings.MEDIA_ROOT)/'embeddings'
with open(EMB_DIR/'classifier.pkl','rb') as f:
    clf = pickle.load(f)
with open(EMB_DIR/'label_encoder.pkl','rb') as f:
    le = pickle.load(f)

img_path = Path(settings.MEDIA_ROOT)/'students'/'4MH22CA008'/'original'/'4MH22CA008_orig_1.jpg'
with open(img_path,'rb') as f:
    data = f.read()
# simulate what test_live_post sends: raw base64 string
b64 = base64.b64encode(data).decode('utf-8')
# server decodes:
img_bytes = base64.b64decode(b64)
frame = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
print('frame shape', frame.shape)

detector = MTCNN()
dets = detector.detect_faces(frame)
print('detections', dets)
face = dets[0]
(x,y,w,h) = face['box']
print('box', x,y,w,h)
x,y = max(0,x), max(0,y)
x2,y2 = x+w, y+h
face_img = frame[y:y2, x:x2]
face_rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)
face_resized = cv2.resize(face_rgb,(160,160))
emb = get_embedding(face_resized).reshape(1,-1).astype('float32')

# apply same KNN logic
if hasattr(clf,'kneighbors'):
    k = min(5, getattr(clf,'n_neighbors',3))
    distances, indices = clf.kneighbors(emb, n_neighbors=k)
    distances = distances[0]; indices_flat = indices[0]
    print('knn distances', distances)
    print('knn indices', indices_flat)
    if hasattr(clf,'predict_proba'):
        probs = clf.predict_proba(emb)[0]
        best_enc = int(np.argmax(probs))
        second_enc = int(np.argsort(probs)[-2]) if len(probs)>1 else best_enc
        confidence = float(probs[best_enc]); second_conf = float(probs[second_enc])
        predicted_usn = le.classes_[best_enc]
        print('probs', probs)
        print('predicted_usn', predicted_usn, 'confidence', confidence, 'second_conf', second_conf)

    # acceptance
    UNKNOWN_THRESHOLD = 0.6
    MARGIN = 0.05
    accepted = False
    if confidence >= UNKNOWN_THRESHOLD and (confidence - second_conf) >= MARGIN:
        accepted = True
    print('accepted?', accepted)
else:
    print('no kneighbors')
