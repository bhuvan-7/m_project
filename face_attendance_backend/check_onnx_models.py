import os
import hashlib
from pathlib import Path
import onnxruntime

MODELS_DIR = Path(__file__).resolve().parent / 'core' / 'models'

print('Models dir:', MODELS_DIR)
if not MODELS_DIR.exists():
    print('Models directory not found')
    raise SystemExit(1)

for p in sorted(MODELS_DIR.glob('*.onnx')):
    try:
        size = p.stat().st_size
        md5 = hashlib.md5(p.read_bytes()).hexdigest()
        print(f'\nFile: {p.name} size={size} bytes md5={md5}')
        # Try load with onnxruntime
        try:
            sess = onnxruntime.InferenceSession(str(p), providers=['CPUExecutionProvider'])
            inputs = sess.get_inputs()
            outputs = sess.get_outputs()
            print('  Loaded OK - inputs:')
            for inp in inputs:
                print(f"    {inp.name}: shape={inp.shape}, type={inp.type}")
            print('  outputs:')
            for out in outputs:
                print(f"    {out.name}: shape={out.shape}, type={out.type}")
        except Exception as e:
            print('  Failed to load with onnxruntime:', e)
    except Exception as e:
        print('  Error reading file:', e)

print('\nDone')