import os
import sys
import pickle
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE','face_attendance_backend.settings')
import django
django.setup()

import numpy as np
from PIL import Image
from core.embeddings import get_embedding
from django.conf import settings

EMB_DIR = Path(settings.MEDIA_ROOT) / 'embeddings'
CLF_PATH = EMB_DIR / 'classifier.pkl'
ENC_PATH = EMB_DIR / 'label_encoder.pkl'

print('embedding dir:', EMB_DIR)
print('classifier exists:', CLF_PATH.exists())
print('encoder exists:', ENC_PATH.exists())

if not CLF_PATH.exists() or not ENC_PATH.exists():
    print('\nERROR: classifier or encoder missing. Run rebuild_all.py / train_classifier first.')
    sys.exit(2)

with open(CLF_PATH,'rb') as f:
    clf = pickle.load(f)
with open(ENC_PATH,'rb') as f:
    le = pickle.load(f)

print('\nLoaded classifier type:', type(clf))
print('Label classes:', list(le.classes_))

# Find two sample images (may be from same student)
student_folder = Path(settings.MEDIA_ROOT)/'students'
all_students = [p.name for p in student_folder.iterdir() if p.is_dir()]
print('Found students:', all_students)

sample_imgs = []
for s in all_students:
    orig = student_folder / s / 'original'
    if orig.exists():
        imgs = sorted([f for f in orig.iterdir() if f.suffix.lower() in ('.jpg','.jpeg','.png')])
        if len(imgs) >= 2:
            sample_imgs = imgs[:2]
            break

if not sample_imgs:
    print('No suitable images found to test')
    sys.exit(3)

print('Testing with images:', sample_imgs)
embs = []
for p in sample_imgs:
    img = Image.open(p).convert('RGB').resize((160,160))
    arr = np.asarray(img)
    emb = get_embedding(arr)
    embs.append(emb)

emb = embs[0].reshape(1,-1).astype('float32')

try:
    if hasattr(clf, 'kneighbors'):
        k = min(5, getattr(clf,'n_neighbors',3))
        distances, indices = clf.kneighbors(emb, n_neighbors=k)
        distances = distances[0]
        indices_flat = indices[0]
        print('\nkneighbors distances:', distances)
        print('kneighbors indices:', indices_flat)

        if hasattr(clf, 'predict_proba'):
            probs = clf.predict_proba(emb)[0]
            best_enc = int(np.argmax(probs))
            second_enc = int(np.argsort(probs)[-2]) if len(probs) > 1 else best_enc
            confidence = float(probs[best_enc])
            second_conf = float(probs[second_enc])
            predicted_usn = le.classes_[best_enc]
            print('\nUsed predict_proba: best=', predicted_usn, 'conf=', confidence)
        else:
            similarities = np.exp(-distances)
            if hasattr(clf, '_y'):
                neigh_enc = clf._y[indices_flat]
                print('neighbor encoded labels:', neigh_enc)
                class_scores = {}
                for enc, sim in zip(neigh_enc, similarities):
                    class_scores[enc] = class_scores.get(enc, 0.0) + float(sim)
                print('class_scores (raw):', class_scores)
                sorted_scores = sorted(class_scores.items(), key=lambda x: x[1], reverse=True)
                best_enc = sorted_scores[0][0]
                second_enc = sorted_scores[1][0] if len(sorted_scores) > 1 else best_enc
                total_score = sum(v for _, v in sorted_scores) or 1.0
                confidence = float(sorted_scores[0][1] / total_score)
                second_conf = float(sorted_scores[1][1] / total_score) if len(sorted_scores) > 1 else 0.0
                predicted_usn = le.classes_[best_enc]
                print('\nAggregated KNN best:', predicted_usn, 'conf=', confidence)
            else:
                pred_enc = int(clf.predict(emb)[0])
                predicted_usn = le.classes_[pred_enc]
                confidence = float(np.exp(-distances[0]))
                second_conf = float(np.exp(-distances[1])) if len(distances) > 1 else 0.0
                print('\nFallback predict best:', predicted_usn, 'conf=', confidence)
    else:
        print('Classifier has no kneighbors; trying predict/predict_proba...')
        if hasattr(clf,'predict_proba'):
            probs = clf.predict_proba(emb)[0]
            best_enc = int(np.argmax(probs))
            predicted_usn = le.classes_[best_enc]
            print('predict_proba best:', predicted_usn)
        else:
            pred_enc = int(clf.predict(emb)[0])
            predicted_usn = le.classes_[pred_enc]
            print('predict best:', predicted_usn)

    print('\nTest finished: predicted_usn=', predicted_usn, 'confidence=', confidence, 'second_conf=', second_conf)
except Exception as e:
    import traceback
    traceback.print_exc()
    print('ERROR during KNN test:', e)
    sys.exit(4)

print('\nAll good.')
