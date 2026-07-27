import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from server.app import app

paths = [r.path for r in app.routes if hasattr(r, 'path')]
filtered = []
for p in paths:
    if p.startswith('/api/demands') or p.startswith('/api/agent') or p.startswith('/api/isde') or p == '/agent':
        filtered.append(p)

print('New routes:', filtered)
print('Total routes:', len(paths))
