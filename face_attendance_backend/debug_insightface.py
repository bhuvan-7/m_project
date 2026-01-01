
import os
import insightface
from insightface.app import FaceAnalysis

print("--- InsightFace Debug Info ---")
app = FaceAnalysis(name='buffalo_l')
# We don't prepare it fully as that might download stuff or use GPU, 
# but simply init might show us paths if we look at internal attributes 
# or we can force the path logic.

# InsightFace usually prepares paths in __init__ or prepare.
# Let's see where it thinks root is.
print(f"Default root: {os.path.expanduser('~/.insightface')}")

# Let's look at the model directory it would use
model_dir = os.path.join(os.path.expanduser('~/.insightface'), 'models', 'buffalo_l')
print(f"Expected model dir: {model_dir}")

if os.path.exists(model_dir):
    print(f"Directory exists: True")
    print("Contents:")
    for f in os.listdir(model_dir):
        print(f" - {f}")
else:
    print(f"Directory exists: False")
    # Check parent
    parent = os.path.dirname(model_dir)
    print(f"Parent ({parent}) exists: {os.path.exists(parent)}")
    if os.path.exists(parent):
        print("Parent contents:")
        for f in os.listdir(parent):
            print(f" - {f}")

print("----------------------------")
