#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test if main.py server loads correctly."""

import sys
import subprocess
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("[TEST] Checking if server can start...")

# Try to import main.py components without running uvicorn
try:
    print("[1/3] Importing FastAPI app...")
    from main import app
    print("      [OK] FastAPI app imported")
except Exception as e:
    print(f"      [ERROR] {e}")
    sys.exit(1)

try:
    print("[2/3] Importing pet configuration...")
    from pet import PORT, URL
    print(f"      [OK] Pet config OK (port {PORT}, url {URL})")
except Exception as e:
    print(f"      [ERROR] {e}")
    sys.exit(1)

try:
    print("[3/3] Checking all modules...")
    import pet
    import sprite_renderer
    import response_selector
    import pet_sprite_renderer
    print("      [OK] All modules load")
except Exception as e:
    print(f"      [ERROR] {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n[READY] Server components OK - ready to launch pet.py")
