import cv2
from pathlib import Path
from core.face_analyzer import get_analyzer

IMG = Path(__file__).resolve().parent / 'media' / 'students' / '4MH22CA008' / 'augmented' / 'aug_0_3977.jpg'
OUTDIR = Path(__file__).resolve().parent / 'media' / 'tmp'
OUTDIR.mkdir(parents=True, exist_ok=True)
OUT = OUTDIR / 'aligned_det_4MH22CA008.jpg'

print('Input:', IMG)
if not IMG.exists():
    print('Input image not found')
    raise SystemExit(1)

img = cv2.imread(str(IMG))
if img is None:
    print('Failed to read image')
    raise SystemExit(1)

an = get_analyzer()
aligned = an.get_aligned_face(img, strict=False)
if aligned is None:
    print('No aligned face returned')
    raise SystemExit(1)

# aligned is 112x112 BGR
cv2.imwrite(str(OUT), aligned)
print('Saved aligned crop to', OUT)
