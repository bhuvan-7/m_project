import numpy as np
import os
from collections import Counter
path = r"c:\Users\Bhuvan M\m_project\face_attendance_backend\media\embeddings\embeddings.npz"
if not os.path.exists(path):
    print("NO_EMBEDDINGS:", path)
    raise SystemExit(0)

data = np.load(path, allow_pickle=True)
X = data['X']
y = data['y']
print(f"total_samples={X.shape[0]}")
counts = Counter(y)
for k, v in counts.items():
    print(k, v)
