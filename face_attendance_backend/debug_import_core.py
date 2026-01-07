import importlib
try:
    m = importlib.import_module('core.embeddings')
    print('core.embeddings loaded from', m.__file__)
    print('first lines:')
    with open(m.__file__, 'r', encoding='utf-8') as f:
        for i in range(1, 30):
            line = f.readline()
            if not line:
                break
            print(f"{i:03}: {line.rstrip()}")
except Exception as e:
    print('Import failed:', e)
