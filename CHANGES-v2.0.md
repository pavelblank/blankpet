# BLANKPET v2.0 - Changes & Fixes

**Status**: Stable working version. Backup created. Ready for new features.

## 1. SPRITE ANIMATION FIX (LOCKED - DO NOT MODIFY)

**File**: `pet_sprite_renderer.py` (lines 17-29, 95-96)

**Problem**: Pet sprite disappeared every 3-5 seconds (frames 4,8 blank)

**Solution**: 
- Added `ANIMATION_FRAME_COUNTS` dictionary with per-animation frame limits
- `idle`: 6 frames, `walk`: 8 frames, `jump`: 5 frames, others: 6 frames
- Changed frame calculation from `frame_num % 8` to `frame_num % valid_frame_count`
- Prevents showing blank frames at indices 3,7

**Status**: ✅ VERIFIED WORKING - LOCKED (Pavel approved: "keep this dont change this again for any reason")

---

## 2. MESSAGE BUBBLE IMPROVEMENTS

**File**: `pet.py` (lines 1637-1662 in `show_bubble()` function)

**Problem**: 
- Large messages overflowed bubble boundary
- Message display time was too short

**Solution**:
- **Bubble sizing**: Now expands dynamically for long messages (no 5-line limit)
- **Line calculation**: Up to 30 chars per line (was 25)
- **Height formula**: 30px base + 18px per line
- **Duration with 5-8s minimum**:
  - Small (≤50 chars): 5 seconds
  - Medium (51-150 chars): 6 seconds
  - Large (150+ chars): 8 seconds
  - Plus scaling: ~30 chars per 5 seconds
  - Maximum: 120 seconds

---

## Code Organization

- **Core Pet Logic**: `pet.py` (1900+ lines)
- **Sprite Rendering**: `pet_sprite_renderer.py` (uses ANIMATION_FRAME_COUNTS)
- **Sprite Management**: `sprite_renderer.py` (loads sprites from assets/pets/)
- **Responses Cache**: `responses.json` (360+ pre-written responses, no LLM)
- **Persona System**: `persona/engine.py` (7 personas available)
- **Admin API**: `admin/api.py` + web UI at localhost:8010

---

## Important Settings

- **Window size**: 220x300 px (reduced for visibility)
- **Sprite scale**: 50% of original size
- **Animation speed**: 400ms per frame
- **Chat window**: Persistent, comic-style bubbles (blue user, green pet)
- **Movement bounds**: pos_x [-60,60], pos_y [-100,65] (keeps sprite on-screen)

---

## Before Adding Features

1. Test in isolation (use test file)
2. Run pet normally to verify no side effects
3. Check git log: `git log --oneline`
4. Create new git commit for each feature: `git add -A && git commit -m "Feature: description"`

## Backup Location

`C:\F- Drive\LOCAL_CLAUD_ SESSIONS\Second Brain\BLANKPET_backups\backup_YYYY-MM-DD_HHMMSS`

Restore with: `git checkout <commit-hash>`
