import os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE','face_attendance_backend.settings')
import django
django.setup()

import pickle
from pathlib import Path
from PIL import Image
import numpy as np
from django.conf import settings
from core.embeddings import get_embedding

EMB_DIR = Path(settings.MEDIA_ROOT)/'embeddings'
with open(EMB_DIR/'classifier.pkl','rb') as f:
    clf = pickle.load(f)
with open(EMB_DIR/'label_encoder.pkl','rb') as f:
    le = pickle.load(f)

print('Classifier type:', type(clf))
print('Label encoder classes:', le.classes_)

img_path = Path(settings.MEDIA_ROOT)/'students'/'4MH22CA008'/'original'/'4MH22CA008_orig_1.jpg'
img = Image.open(img_path).convert('RGB').resize((160,160))
arr = np.asarray(img)
emb = get_embedding(arr).reshape(1,-1).astype('float32')

print('\nRunning kneighbors...')
if hasattr(clf,'kneighbors'):
    k = min(5, getattr(clf,'n_neighbors',3))
    distances, indices = clf.kneighbors(emb, n_neighbors=k)
    print('distances:', distances)
    print('indices:', indices)
    distances = distances[0]; indices_flat = indices[0]
    print('indices_flat:', indices_flat)
    if hasattr(clf,'predict_proba'):
        probs = clf.predict_proba(emb)[0]
        print('predict_proba shape:', probs.shape)
        print('probs[:10]:', probs[:10])
        best_enc = int(np.argmax(probs))
        second_enc = int(np.argsort(probs)[-2]) if len(probs)>1 else best_enc
        print('best_enc', best_enc, 'second_enc', second_enc)
        print('label for best_enc:', le.classes_[best_enc])
        print('confidence', float(probs[best_enc]), 'second_conf', float(probs[second_enc]))
    if hasattr(clf,'_y'):
        neigh_enc = clf._y[indices_flat]
        print('neighbor encoded labels (clf._y):', neigh_enc)
        sims = np.exp(-distances)
        print('sims:', sims)
        class_scores = {}
        for enc, sim in zip(neigh_enc, sims):
            class_scores[enc] = class_scores.get(enc,0)+float(sim)
        print('class_scores', class_scores)

# acceptance check
UNKNOWN_THRESHOLD = 0.65
MARGIN = 0.10
if hasattr(clf,'predict_proba'):
    conf = float(np.max(clf.predict_proba(emb)[0]))
    sorted_probs = np.sort(clf.predict_proba(emb)[0])
    second = float(sorted_probs[-2]) if len(sorted_probs)>1 else 0.0
    print('accept?', conf>=UNKNOWN_THRESHOLD and (conf-second)>=MARGIN, conf, second)
else:
    print('No predict_proba; cannot check accept')
