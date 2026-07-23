#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Quick test of sprite + response integration."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

print("Testing sprite renderer...")
try:
    from sprite_renderer import get_sprite_manager
    sm = get_sprite_manager()
    print(f"[OK] Sprites loaded: {len(sm.sprites)} characters")
    print(f"     Available: {', '.join(sm.list_characters())}")
except Exception as e:
    print(f"[ERROR] Sprite error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\nTesting response selector...")
try:
    from response_selector import get_response_selector
    rs = get_response_selector()
    total_responses = sum(len(v) if isinstance(v, list) else 0 for v in rs.responses.values())
    print(f"[OK] Responses loaded: {total_responses} total")
except Exception as e:
    print(f"[ERROR] Response error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\nTesting response logic...")
try:
    test_inputs = ["hello", "water", "task", "tell me a joke", "thank you"]
    for inp in test_inputs:
        resp = rs.get_response(inp)
        # Remove emojis for terminal compatibility
        resp_clean = ''.join(c if ord(c) < 128 else '?' for c in resp[:40])
        print(f"  Input: '{inp}' -> '{resp_clean}...'")
except Exception as e:
    print(f"[ERROR] Response logic error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\nTesting autonomous response...")
try:
    auto_resp = rs.get_autonomous_response()
    print(f"[OK] Auto response: '{auto_resp}'")
except Exception as e:
    print(f"[ERROR] Auto response error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n[READY] All systems OK!")
