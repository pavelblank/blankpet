# BLANKPET Implementation Plan — Sprite-Based Living Pet

**Date:** 2026-07-23  
**Backup:** BLANKPET-BACKUP-20260723-124357  
**Goal:** Make pet look alive with real sprites + interactive responses

---

## PHASE 1: Sprite Integration (CRITICAL)

### What's Broken Now
- `pet.py` uses canvas-drawn shapes (ovals + simple features)
- All 14 characters look similar
- Source repos have 20+ real sprites (CoPet: dog, panda, dragon, tiger, etc.) but they're NOT USED
- Admin panel's "Characters" upload feature doesn't connect to pet.py

### What We'll Fix
1. **Copy 20 sprite assets** from `sources/CoPet/src-tauri/assets/pets/` to `assets/pets/`
   - Each pet: `pet.json` + `spritesheet.webp`
   - Metadata: frameWidth, frameHeight, gridColumns, gridRows

2. **Create sprite renderer** in new file: `sprite_renderer.py`
   - Load sprite sheets from PIL/Pillow
   - Extract frames by grid position (e.g., row 0 = idle, row 1 = walk, etc.)
   - Cache rendered frames in memory
   - Map animations to sprite rows

3. **Replace canvas drawing** in `pet.py`
   - Replace `draw_character()` canvas oval + ears with sprite rendering
   - Load active persona's sprite on startup
   - Render current animation frame each cycle
   - Support persona switching (load new sprite)

4. **Sprite Animation Mapping** (from CoPet grid structure)
   - Row 0: Idle (8 frames)
   - Row 1: Walk (8 frames)
   - Row 2: Jump (8 frames)
   - Row 3: Dance (8 frames)
   - ... (up to 9 rows max per CoPet format)

---

## PHASE 2: Interactive Responses (ACTIVE PET)

### What We'll Add
1. **Canned Response Database** (`responses.json`)
   - 1000+ pre-written responses cached locally
   - Categories: greetings, news, tech, games, tips, reminders, jokes, questions, motivational
   - NO LLM REQUIRED for offline mode
   - Format: `{"category": "greetings", "responses": ["Hi Pavel!", "Hello there!", ...]}`

2. **Smart Response Logic**
   - User says "hello" → pick random greeting
   - User says "what time is it" → show time + motivational tip
   - User says "test" → check calendar/reminders, respond accordingly
   - Fallback to LLM only if no category match

3. **Autonomous Behavior** (already works, keep it)
   - Speech every 30-90 seconds
   - Mood-based expressions
   - Movements: walk, jump, dance, spin

4. **Reminders Integration** (already has API, enhance it)
   - Check every 60s if reminder is due
   - Show popup + sound alert
   - Pet plays celebratory animation
   - Log interaction

5. **Memory of User Habits** (from persona system)
   - Store: work hours, favorite games, coffee times, break patterns
   - Pet learns when to suggest breaks ("You've been working 3 hours, time for water!")
   - Praise when completing tasks

---

## PHASE 3: Visual Polish (ALIVE FEELING)

### What We'll Enhance
1. **Sprite Quality**
   - 20+ different-looking characters (not ovals!)
   - Each 192×208px with 9-state animations
   - Webp format (small file size)

2. **Message Display** (already ~12-20s, keep it)
   - Font: Bold 11pt (keep current)
   - Stay visible while user reads
   - Long responses = longer display time
   - Emoji support (hearts, stars, etc.)

3. **Playful Interactions**
   - Pet looks at cursor (already partially there)
   - Pet responds to double-click with celebration
   - Pet "follows" mouse during activity
   - Personality-specific reactions

4. **State Indicators**
   - Show mood/energy/hunger as small icons
   - Pet yawns when tired
   - Pet gets smaller when hungry
   - Love hearts when affection high

---

## PHASE 4: Offline Responses (NO HALLUCINATION)

### Response Database Structure
```json
{
  "greetings": [
    "Hey there!",
    "Good to see you!",
    "Ready to play?"
  ],
  "news": [
    "Did you hear about the new AI update?",
    "Tech news: Latest GPU is 50% faster!"
  ],
  "reminders": [
    "Don't forget to drink water!",
    "Take a break, you've been working for 2 hours",
    "Stand up and stretch!"
  ],
  "tips": [
    "Tip: Save your work often",
    "Pro tip: Use keyboard shortcuts to save time"
  ],
  "jokes": [
    "Why did the programmer quit? Because they didn't get arrays.",
    "How many programmers does it take to change a light bulb? None, that's a hardware problem!"
  ],
  "questions": [
    "What are you working on today?",
    "How's your day going?",
    "Want to play a game?"
  ]
}
```

---

## PHASE 5: Task + Reminder Integration

### What Already Works
- Right-click → Tasks & Reminders submenu
- Input dialogs to add tasks
- API calls to backend

### What We'll Enhance
1. **Persistent Storage** (SQLite + JSON)
   - Store tasks: title, due date/time, priority, category
   - Store reminders: title, time, topic, details
   - Show count in title bar ("Pet [3 tasks, 1 due]")

2. **Smart Alerts**
   - Pet shows popup 5 min before reminder
   - Pet animation for task completion
   - Cross off completed tasks
   - Summary at end of day

3. **Calendar Sync** (integrate existing API)
   - Show today's events
   - Suggest "you have meeting in 10 min"
   - Remind of birthdays

---

## IMPLEMENTATION ORDER (NO HALLUCINATION)

1. **Fix pet.py syntax** (if any errors)
2. **Copy 20 sprite assets** from sources/CoPet
3. **Create sprite_renderer.py** → PIL-based frame extraction
4. **Replace canvas drawing** in pet.py with sprite rendering
5. **Create responses.json** → 1000+ canned responses
6. **Update response logic** → category-based selection
7. **Test each persona** → verify sprites display correctly
8. **Test interactions** → chat, reminders, tasks, animations
9. **Backup working version** → BLANKPET-WORKING
10. **Ready for user testing**

---

## Testing Checklist (YOU VERIFY)

- [ ] Pet starts without errors
- [ ] Pet displays correct sprite (not canvas ovals)
- [ ] Persona switching loads new sprite
- [ ] Animations smooth (walk, jump, dance, idle)
- [ ] Right-click menu works (chat, tasks, reminders, care, personas)
- [ ] Chat responds with local database (no LLM needed)
- [ ] Reminders show at correct times
- [ ] Tasks can be added/completed
- [ ] Pet shows emoji/hearts for mood
- [ ] Sound effects work
- [ ] No crashes after 10 minutes idle

---

## Files to Create/Modify

### New Files
- `sprite_renderer.py` — sprite loading + frame extraction
- `assets/pets/` — copy 20 sprite folders from sources/CoPet
- `responses.json` — 1000+ canned responses database
- `response_selector.py` — category-based response logic

### Modify
- `pet.py` — replace canvas drawing with sprite rendering
- `main.py` — ensure API endpoints work

### Keep (Don't Touch)
- `admin/` — admin panel (separate system)
- `config/personas/` — persona YAML files
- All integration APIs (calendar, reminders, todo, etc.)

---

**Status:** Ready to implement. No hallucination — only copy what exists, create simple sprite renderer, use cached responses.
