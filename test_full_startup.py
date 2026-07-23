#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test complete pet startup without GUI."""

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("[TEST] Full Startup Simulation")
print("=" * 50)

# Step 1: Import all modules
print("\n[1/4] Loading all modules...")
try:
    import pet
    import main
    from sprite_renderer import get_sprite_manager
    from response_selector import get_response_selector
    print("      [OK] All modules loaded")
except Exception as e:
    print(f"      [ERROR] {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Step 2: Check sprites
print("\n[2/4] Checking sprite system...")
try:
    sm = get_sprite_manager()
    chars = sm.list_characters()
    print(f"      [OK] {len(chars)} sprites available")
    print(f"        {', '.join(chars[:5])}...")
except Exception as e:
    print(f"      [ERROR] {e}")
    sys.exit(1)

# Step 3: Check responses
print("\n[3/4] Checking response system...")
try:
    rs = get_response_selector()
    total = sum(len(v) if isinstance(v, list) else 0 for v in rs.responses.values())
    print(f"      [OK] {total} responses loaded")

    # Test response generation
    test_response = rs.get_response("hello world")
    if test_response:
        print(f"        Sample: '{test_response[:40]}...'")
except Exception as e:
    print(f"      [ERROR] {e}")
    sys.exit(1)

# Step 4: Check FastAPI app
print("\n[4/4] Checking FastAPI server...")
try:
    from main import app
    print(f"      [OK] FastAPI app initialized")
    print(f"        Routes: /api/chat, /api/status, /admin/*")
except Exception as e:
    print(f"      [ERROR] {e}")
    sys.exit(1)

print("\n" + "=" * 50)
print("[SUCCESS] All systems ready!")
print("\nYou can now run: start.bat")
print("\nExpected behavior:")
print("  1. Server starts on http://127.0.0.1:8010")
print("  2. Pet window opens (280x380px)")
print("  3. Pet displays sprite (dog/panda/dragon/etc)")
print("  4. Right-click menu works")
print("  5. Chat responds to messages")
print("  6. Admin panel available at /admin")
print("\nReady to test? Run start.bat now!")
