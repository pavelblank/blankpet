"""
BLANKPET — Response pool
========================
One place that answers "give me a line from category X", with two jobs:

1. **Merging.** The base pool is responses.json. Anything dropped into
   `content_packs/*.json` is merged on top, category by category, so the pet's
   vocabulary can grow by adding a file — no code change, no edit to the
   original responses.json.

2. **No repeats.** This is the part that actually stops the pet feeling
   repetitive. `random.choice` repeats far sooner than people expect: with 100
   lines, a repeat inside 20 picks is more likely than not, so simply making the
   pool bigger does not fix it. Instead each category is shuffled into a queue
   and walked through end to end — every line in the category is used exactly
   once before any is used again. The cursor is persisted, so a restart does not
   reset the pet back to the same handful of favourites.

With ~1,200 lines across the pools and a pet that speaks roughly 400 times a
day, a given line comes back around once every few days at the earliest, and
most categories cycle far more slowly than that.
"""
import json
import random
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent
RESPONSES_FILE = BASE_DIR / "responses.json"
PACKS_DIR = BASE_DIR / "content_packs"
ROTATION_FILE = BASE_DIR / "storage" / "response_rotation.json"

_lock = threading.Lock()
_pool_cache = {"data": None, "signature": None, "loaded_at": 0.0}
_rotation = None          # {category: {"order": [...], "cursor": int}}
_rotation_dirty = False
_last_saved = 0.0
SAVE_INTERVAL = 30        # seconds between rotation writes; the file is tiny but
                          # the pet speaks constantly and this is on the UI path


def _sources():
    """Every file that feeds the pool, newest mtime included in the signature so
    edits are picked up without a restart."""
    files = [RESPONSES_FILE]
    if PACKS_DIR.is_dir():
        files.extend(sorted(PACKS_DIR.glob("*.json")))
    return files


def _signature():
    parts = []
    for f in _sources():
        try:
            parts.append(f"{f.name}:{f.stat().st_mtime}")
        except OSError:
            pass
    return "|".join(parts)


def _merge(into: dict, extra: dict):
    """Lists extend (and de-duplicate); dicts update; scalars are ignored."""
    for key, value in extra.items():
        if isinstance(value, list):
            existing = into.setdefault(key, [])
            seen = set(existing)
            for item in value:
                if item not in seen:
                    existing.append(item)
                    seen.add(item)
        elif isinstance(value, dict):
            into.setdefault(key, {}).update(value)


def pool() -> dict:
    """The merged pool, reloaded whenever any source file changes on disk."""
    sig = _signature()
    if _pool_cache["data"] is not None and _pool_cache["signature"] == sig:
        return _pool_cache["data"]
    merged = {}
    for f in _sources():
        try:
            _merge(merged, json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue  # a malformed pack must never silence the pet
    _pool_cache.update({"data": merged, "signature": sig, "loaded_at": time.time()})
    return merged


def categories() -> dict:
    """category -> number of lines, for the admin page."""
    return {k: len(v) for k, v in pool().items() if isinstance(v, list)}


def total_lines() -> int:
    return sum(categories().values())


def _load_rotation():
    global _rotation
    if _rotation is not None:
        return _rotation
    try:
        _rotation = json.loads(ROTATION_FILE.read_text(encoding="utf-8"))
        if not isinstance(_rotation, dict):
            _rotation = {}
    except Exception:
        _rotation = {}
    return _rotation


def _save_rotation(force=False):
    global _rotation_dirty, _last_saved
    now = time.time()
    if not force and (not _rotation_dirty or now - _last_saved < SAVE_INTERVAL):
        return
    try:
        ROTATION_FILE.parent.mkdir(parents=True, exist_ok=True)
        ROTATION_FILE.write_text(json.dumps(_rotation), encoding="utf-8")
        _rotation_dirty = False
        _last_saved = now
    except Exception:
        pass  # losing the cursor costs nothing but a reshuffle


def pick(category: str):
    """Next line from `category`, or None if the category is empty/missing.

    Walks a shuffled queue so the whole category is exhausted before anything
    repeats. When the source list changes size the queue is rebuilt, which is
    also what makes a newly dropped content pack take effect immediately.
    """
    global _rotation_dirty
    items = pool().get(category)
    if not isinstance(items, list) or not items:
        return None
    with _lock:
        rot = _load_rotation()
        state = rot.get(category)
        order = state.get("order") if isinstance(state, dict) else None
        cursor = state.get("cursor", 0) if isinstance(state, dict) else 0
        # Rebuild when the queue is missing, finished, or no longer matches the
        # source list (a pack was added, an entry edited).
        if not order or cursor >= len(order) or len(order) != len(items):
            order = list(range(len(items)))
            random.shuffle(order)
            cursor = 0
        index = order[cursor]
        rot[category] = {"order": order, "cursor": cursor + 1}
        _rotation_dirty = True
        _save_rotation()
    return items[index % len(items)]


def pick_from(category_list, weights=None):
    """Weighted pick of a category, then a no-repeat line from it. Falls back
    through the remaining categories rather than returning nothing."""
    cats = [c for c in category_list if c in pool()]
    if not cats:
        return None
    if weights:
        weights = [w for c, w in zip(category_list, weights) if c in pool()]
        order = random.choices(cats, weights=weights, k=len(cats))
    else:
        order = random.sample(cats, len(cats))
    for cat in order:
        line = pick(cat)
        if line:
            return line
    return None


def flush():
    """Persist the rotation cursors — call on shutdown."""
    with _lock:
        _save_rotation(force=True)
