import sys
import os
import numpy as np
import pickle
from pathlib import Path
from sklearn.metrics.pairwise import cosine_distances

BASE = Path(__file__).resolve().parent
EMB_DIR = BASE / "media" / "embeddings"

def load_npz():
    p = EMB_DIR / "embeddings.npz"
    if not p.exists():
        print("embeddings.npz not found at", p)
        return None
    data = np.load(p, allow_pickle=True)
    X = data["X"]
    y = data["y"]
    return X, y

def load_pkl():
    p = EMB_DIR / "embeddings.pkl"
    if not p.exists():
        print("embeddings.pkl not found at", p)
        return None
    with open(p, "rb") as f:
        return pickle.load(f)

def load_classifier():
    clf_p = EMB_DIR / "classifier.pkl"
    enc_p = EMB_DIR / "label_encoder.pkl"
    clf = enc = None
    if clf_p.exists():
        try:
            with open(clf_p, "rb") as f:
                clf = pickle.load(f)
        except Exception as e:
            print("Failed to load classifier.pkl:", e)
    if enc_p.exists():
        try:
            with open(enc_p, "rb") as f:
                enc = pickle.load(f)
        except Exception as e:
            print("Failed to load label_encoder.pkl:", e)
    return clf, enc

def avg_npz_embedding(X, y, usn):
    idx = np.where(y == usn)[0]
    if len(idx) == 0:
        return None
    return np.mean(X[idx], axis=0)

def euclid(a, b):
    return np.linalg.norm(a - b)

def cosine_sim(a,b):
    # return cosine distance
    return float(cosine_distances(a.reshape(1,-1), b.reshape(1,-1))[0,0])

def main(usn_a, usn_b):
    print("DEBUG: embeddings folder:", EMB_DIR)

    npz = load_npz()
    pkl = load_pkl()
    clf, enc = load_classifier()

    if npz is None and pkl is None:
        print("No embeddings found. Exiting.")
        return

    if npz is not None:
        X, y = npz
        print(f"Loaded embeddings.npz → samples={len(X)}, unique_labels={len(np.unique(y))}")
    else:
        X = y = None

    if pkl is not None:
        print(f"Loaded embeddings.pkl → entries={len(pkl)} (ArcFace avg embeddings?)")

    if enc is not None:
        try:
            classes = list(enc.classes_)
            print("Label encoder classes sample:", classes[:10])
        except Exception:
            print("Label encoder present but failed to read classes")

    # Compute averages and distances for the two USNs
    print(f"\nComparing: {usn_a}  vs  {usn_b}\n")

    if X is not None and y is not None:
        avg_a = avg_npz_embedding(X, y, usn_a)
        avg_b = avg_npz_embedding(X, y, usn_b)
        if avg_a is not None and avg_b is not None:
            print("NPZ avg euclidean:", euclid(avg_a, avg_b))
            print("NPZ avg cosine_distance:", cosine_sim(avg_a, avg_b))
        else:
            print("One or both USNs missing in embeddings.npz -> cannot compare averages")

    if pkl is not None:
        arc = pkl
        a_arc = arc.get(usn_a)
        b_arc = arc.get(usn_b)
        if a_arc is not None and b_arc is not None:
            print("ArcFace avg euclidean:", euclid(a_arc, b_arc))
            print("ArcFace avg cosine_distance:", cosine_sim(a_arc, b_arc))
        else:
            print("One or both USNs missing in embeddings.pkl (ArcFace)")

    # If classifier exists, show kneighbors for the average of usn_a
    if clf is not None and X is not None and y is not None:
        # build per-sample map
        try:
            # compute avg embedding of usn_a using npz samples
            avg = avg_npz_embedding(X, y, usn_a)
            if avg is None:
                print("No npz samples for", usn_a)
            else:
                emb = avg.reshape(1, -1)
                if hasattr(clf, 'kneighbors'):
                    k = min(5, getattr(clf, 'n_neighbors', 3))
                    dists, idxs = clf.kneighbors(emb, n_neighbors=k)
                    print(f"\nKNN neighbors for avg({usn_a}) → distances={dists[0]}, indices={idxs[0]}")
                    # show labels of neighbor samples
                    neigh_labels = None
                    if hasattr(clf, '_y'):
                        neigh_enc = clf._y[idxs[0]]
                        # if label encoder present, map
                        if enc is not None:
                            neigh_labels = [enc.classes_[int(e)] for e in neigh_enc]
                        else:
                            neigh_labels = list(neigh_enc)
                        print("Neighbor encoded labels:", neigh_enc)
                        print("Neighbor labels:", neigh_labels)
                else:
                    print("Classifier has no kneighbors method; type:", type(clf))
        except Exception as e:
            print("Classifier neighbor debug failed:", e)

    print("\nDone.")

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python debug_recog_check.py <USN_A> <USN_B>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
