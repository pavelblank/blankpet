"""
BLANKPET Desktop Pet v2 - Ultimate AI Companion
================================================
Built with inspiration from pet-mochi, vibe-pet, DesktopDuck, tiny-roommate,
CoPet, AI-Pet, xiaodouding, lulu-dusk-codex-pet, and Flick.

Features:
- Proper state machine (pet-mochi style)
- Mood system with derived emotions
- Movement engine - pet wanders your screen
- Frame-based animation sequences per state
- Agent state visualization
- Multi-character ready
- Notification display for reminders/nudges
"""
import tkinter as tk
import json, math, random, threading, logging, urllib.request
from collections import deque

logger = logging.getLogger("blankpet.desktop")
API = "http://127.0.0.1:8010"

# Colors for different personas
PERSONAS = {
    "blanky": {"body": "#6366f1", "eyes": "#1a1a2e", "blush": "#c7d2fe", "inner_ear": "#a78bfa", "mouth": "#4f46e5"},
    "mochi": {"body": "#f472b6", "eyes": "#831843", "blush": "#fce7f3", "inner_ear": "#f9a8d4", "mouth": "#db2777"},
    "duck": {"body": "#fbbf24", "eyes": "#78350f", "blush": "#fef3c7", "inner_ear": "#fde68a", "mouth": "#d97706"},
}

# Animation frame sequences (vibe-pet style)
ANIM_FRAMES = {
    "idle":        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0],  # occasional blink
    "happy":       [0, 0, 1, 1, 2, 2, 1, 1, 0, 0],
    "thinking":    [3, 3, 3, 4, 4, 4, 3, 3, 3],
    "sleep":       [5, 5, 5, 5, 5, 5],
    "confused":    [6, 6, 6, 7, 7, 6, 6],
    "celebrate":   [8, 9, 8, 9, 8, 9, 0, 0],
    "sad":         [10, 10, 11, 11, 10, 10],
    "listening":   [4, 4, 3, 3, 4, 4],
}

C_BG = "white"

class PetState:
    """State machine for the pet - tracks hidden stats and intent."""
    def __init__(self):
        self.mood = 80       # 0-100 overall happiness
        self.energy = 100    # 0-100 energy level
        self.hunger = 0      # 0-100 hunger
        self.affection = 50  # 0-100 affection towards user
        self.curiosity = 50  # 0-100 desire to explore
        self.state = "idle"  # Current visual state
        self.intent = "idle" # What the pet WANTS to do
        self.prev_state = "idle"
        self.state_timer = 0
        self.cursor_near = False
        self.dragged = False

    def derive_mood(self):
        """Derive the actual mood from hidden stats (pet-mochi pattern)."""
        if self.energy < 20:
            return "sleep"
        if self.mood < 30:
            return "sad"
        if self.affection > 80 and self.cursor_near:
            return "happy"
        if self.mood > 70 and self.energy > 60:
            return "happy"
        if self.state == "thinking":
            return "thinking"
        return "idle"

    def decay(self):
        """Stats decay over time."""
        self.energy = max(0, self.energy - 0.2)
        self.mood = max(0, self.mood - 0.1)
        self.hunger = min(100, self.hunger + 0.15)
        self.curiosity = min(100, self.curiosity + 0.05)

    def boost(self, mood=0, energy=0, affection=0):
        self.mood = min(100, self.mood + mood)
        self.energy = min(100, self.energy + energy)
        self.affection = min(100, self.affection + affection)


class DesktopPet:
    def __init__(self, persona="blanky"):
        self.root = tk.Tk()
        self.root.title("BLANKPET")
        self.root.configure(bg=C_BG)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", C_BG)

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.win_w, self.win_h = 180, 220
        self.start_x, self.start_y = sw - 230, sh - 280
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.start_x}+{self.start_y}")

        self.canvas = tk.Canvas(self.root, width=self.win_w, height=self.win_h,
                                bg=C_BG, highlightthickness=0)
        self.canvas.pack()

        # State machine
        self.pstate = PetState()

        # Persona colors
        self.colors = PERSONAS.get(persona, PERSONAS["blanky"])

        # Movement
        self.pos_x, self.pos_y = self.start_x, self.start_y
        self.target_x, self.target_y = self.start_x, self.start_y
        self.move_speed = 1.5
        self.walk_timer = 0
        self.dir = 1  # 1 = facing right, -1 = facing left

        # Drag state
        self.dragging = False
        self.drag_off_x, self.drag_off_y = 0, 0

        # Animation frame counter
        self.frame = 0
        self.anim_idx = 0
        self.anim_counter = 0
        self.anim_speed = 6  # frames between animation steps

        # Speech bubble
        self.speech_objs = None

        # Parts dict
        self.parts = {}
        self._draw_character()

        # Notifications queue
        self.notifications = deque(maxlen=5)

        # Bindings
        self.canvas.bind("<Button-1>", self._on_drag_start)
        self.canvas.bind("<B1-Motion>", self._on_drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_drag_end)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Enter>", lambda e: self._set_cursor_near(True))
        self.canvas.bind("<Leave>", lambda e: self._set_cursor_near(False))

        # Start loops
        self.root.after(33, self._update_loop)     # ~30 FPS
        self.root.after(5000, self._status_poll)
        self.root.after(10000, self._notify_poll)

        self._say("Hey there! I'm your BLANKPET!", 3000)
        self._pick_new_target()

    # ─── DRAW CHARACTER ──────────────────────────────────────────

    def _draw_character(self):
        cx, cy = self.win_w//2, self.win_h//2 - 5
        self.cx, self.cy = cx, cy
        C = self.colors
        p = {}

        # Body
        p["body"] = self.canvas.create_oval(cx-35, cy+5, cx+35, cy+62, fill=C["body"], outline="")
        # Head
        p["head"] = self.canvas.create_oval(cx-28, cy-35, cx+28, cy+18, fill=C["body"], outline="")
        # Ears
        p["ear_l"] = self.canvas.create_oval(cx-33, cy-48, cx-14, cy-22, fill=C["body"], outline="")
        p["ear_r"] = self.canvas.create_oval(cx+14, cy-48, cx+33, cy-22, fill=C["body"], outline="")
        p["ear_in_l"] = self.canvas.create_oval(cx-30, cy-45, cx-17, cy-25, fill=C["inner_ear"], outline="")
        p["ear_in_r"] = self.canvas.create_oval(cx+17, cy-45, cx+30, cy-25, fill=C["inner_ear"], outline="")
        # Eyes
        p["eye_l"] = self.canvas.create_oval(cx-14, cy-20, cx-3, cy-7, fill="white", outline="")
        p["eye_r"] = self.canvas.create_oval(cx+3, cy-20, cx+14, cy-7, fill="white", outline="")
        # Pupils
        p["pupil_l"] = self.canvas.create_oval(cx-11, cy-17, cx-6, cy-12, fill=C["eyes"], outline="")
        p["pupil_r"] = self.canvas.create_oval(cx+6, cy-17, cx+11, cy-12, fill=C["eyes"], outline="")
        # Mouth
        p["mouth"] = self.canvas.create_arc(cx-7, cy-4, cx+7, cy+5, start=0, extent=-180,
                                             style=tk.ARC, outline=C["mouth"], width=2)
        # Blush
        p["blush_l"] = self.canvas.create_oval(cx-24, cy-10, cx-15, cy-5, fill=C["blush"], outline="", stipple="gray25")
        p["blush_r"] = self.canvas.create_oval(cx+15, cy-10, cx+24, cy-5, fill=C["blush"], outline="", stipple="gray25")
        # Arms
        p["arm_l"] = self.canvas.create_oval(cx-50, cy+18, cx-33, cy+32, fill=C["body"], outline="")
        p["arm_r"] = self.canvas.create_oval(cx+33, cy+18, cx+50, cy+32, fill=C["body"], outline="")
        # Feet
        p["foot_l"] = self.canvas.create_oval(cx-18, cy+58, cx+2, cy+70, fill=C["body"], outline="")
        p["foot_r"] = self.canvas.create_oval(cx-2, cy+58, cx+18, cy+70, fill=C["body"], outline="")
        # Tail
        p["tail"] = self.canvas.create_line(cx+33, cy+28, cx+52, cy+14, cx+56, cy-8,
                                             cx+52, cy-22, smooth=True, width=4, fill=C["body"], capstyle=tk.ROUND)
        self.parts = p

    def _set_expression(self, expr):
        """Set facial expression based on state."""
        cx, cy = self.cx, self.cy
        C = self.colors

        # Reset eyes
        self.canvas.itemconfig(self.parts["eye_l"], fill="white", outline="")
        self.canvas.itemconfig(self.parts["eye_r"], fill="white", outline="")

        if expr == "normal":
            self.canvas.itemconfig(self.parts["mouth"], start=0, extent=-180)
            self.canvas.coords(self.parts["pupil_l"], cx-11, cy-17, cx-6, cy-12)
            self.canvas.coords(self.parts["pupil_r"], cx+6, cy-17, cx+11, cy-12)
        elif expr == "happy":
            self.canvas.itemconfig(self.parts["mouth"], start=-20, extent=-140)
            self.canvas.coords(self.parts["pupil_l"], cx-10, cy-16, cx-7, cy-13)
            self.canvas.coords(self.parts["pupil_r"], cx+7, cy-16, cx+10, cy-13)
        elif expr == "sleep":
            self.canvas.itemconfig(self.parts["mouth"], start=0, extent=0)
            self.canvas.itemconfig(self.parts["eye_l"], fill=C["body"], outline=C["body"])
            self.canvas.itemconfig(self.parts["eye_r"], fill=C["body"], outline=C["body"])
        elif expr == "thinking":
            self.canvas.itemconfig(self.parts["mouth"], start=0, extent=-90)
            self.canvas.coords(self.parts["pupil_l"], cx-9, cy-19, cx-4, cy-13)
            self.canvas.coords(self.parts["pupil_r"], cx+4, cy-19, cx+9, cy-13)
        elif expr == "sad":
            self.canvas.itemconfig(self.parts["mouth"], start=0, extent=180)
            self.canvas.coords(self.parts["pupil_l"], cx-12, cy-16, cx-5, cy-12)
            self.canvas.coords(self.parts["pupil_r"], cx+5, cy-16, cx+12, cy-12)
        elif expr == "surprised":
            self.canvas.itemconfig(self.parts["mouth"], start=-10, extent=-160)
            self.canvas.coords(self.parts["pupil_l"], cx-10, cy-16, cx-7, cy-12)
            self.canvas.coords(self.parts["pupil_r"], cx+7, cy-16, cx+10, cy-12)
        elif expr == "confused":
            self.canvas.itemconfig(self.parts["mouth"], start=0, extent=180)
            self.canvas.coords(self.parts["pupil_l"], cx-13, cy-17, cx-8, cy-12)
            self.canvas.coords(self.parts["pupil_r"], cx+9, cy-17, cx+14, cy-12)

    # ─── SPEECH BUBBLE ───────────────────────────────────────────

    def _say(self, text, duration=3000):
        if self.speech_objs:
            for o in self.speech_objs:
                self.canvas.delete(o)
        cx, cy = self.cx, self.cy
        bw = min(len(text)*7 + 30, 170)
        bx = cx - bw//2
        by = cy - 85
        bg = self.canvas.create_rectangle(bx, by, bx+bw, by+34, fill="white", outline="#ddd", width=1)
        tx = self.canvas.create_text(cx, by+17, text=text, font=("Segoe UI", 9), fill="#333", width=bw-14)
        tl = self.canvas.create_polygon(cx-5, by+34, cx+5, by+34, cx, by+42, fill="white", outline="white")
        self.speech_objs = [bg, tx, tl]
        self.root.after(duration, self._hide_speech)

    def _hide_speech(self):
        if self.speech_objs:
            for o in self.speech_objs:
                try:
                    self.canvas.delete(o)
                except:
                    pass
            self.speech_objs = None

    def _queue_notification(self, text, duration=4000):
        """Queue a notification to show after current one."""
        self.notifications.append((text, duration))
        if len(self.notifications) == 1:
            self._show_next_notification()

    def _show_next_notification(self):
        if not self.notifications:
            return
        text, duration = self.notifications[0]
        self._say(text, duration)
        self.root.after(duration + 500, self._notification_done)

    def _notification_done(self):
        if self.notifications:
            self.notifications.popleft()
        self._show_next_notification()

    # ─── INTERACTIONS ────────────────────────────────────────────

    def _on_drag_start(self, event):
        self.dragging = True
        self.drag_off_x, self.drag_off_y = event.x_root, event.y_root
        self.pstate.dragged = True
        self._set_expression("surprised")

    def _on_drag_move(self, event):
        if not self.dragging:
            return
        dx = event.x_root - self.drag_off_x
        dy = event.y_root - self.drag_off_y
        self.pos_x += dx
        self.pos_y += dy
        self.drag_off_x, self.drag_off_y = event.x_root, event.y_root
        self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")

    def _on_drag_end(self, event):
        self.dragging = False
        self.pstate.dragged = False
        self.pstate.boost(mood=5, affection=3)
        self._set_expression("happy")
        self._say("All stretched!", 1500)
        self.root.after(2000, lambda: self._set_expression("normal"))

    def _on_right_click(self, event):
        entry = tk.Entry(self.root, font=("Segoe UI", 9), bd=0,
            highlightthickness=1, highlightbackground="#ddd",
            relief=tk.FLAT, bg="white", fg="#333")
        entry.place(x=10, y=self.win_h-35, width=160, height=28)
        entry.focus()
        entry.bind("<Return>", lambda ev: self._on_chat_send(entry))
        entry.bind("<Escape>", lambda ev: entry.destroy())

    def _on_double_click(self, event):
        self._set_expression("happy")
        self.pstate.boost(mood=10, affection=5)
        self._say("Yay!", 2000)
        self.root.after(2000, lambda: self._set_expression("normal"))

    def _set_cursor_near(self, near):
        self.pstate.cursor_near = near
        if near and self.pstate.state == "sleep":
            self._wake_up()

    def _wake_up(self):
        self.pstate.boost(energy=15)
        self._set_expression("happy")
        self._say("Oh hey there!", 2000)
        self.root.after(2000, lambda: self._set_expression("normal"))

    # ─── CHAT ────────────────────────────────────────────────────

    def _on_chat_send(self, entry):
        msg = entry.get().strip()
        entry.destroy()
        if not msg:
            return
        self.pstate.state = "thinking"
        self._set_expression("thinking")
        self._say("Thinking...", 5000)

        def do_chat():
            try:
                data = json.dumps({"message": msg}).encode()
                req = urllib.request.Request(f"{API}/api/chat", data=data,
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as resp:
                    result = json.loads(resp.read())
                self.root.after(0, lambda: self._on_chat_result(result.get("response", "Hmm!")))
            except Exception:
                self.root.after(0, self._on_chat_error)
        threading.Thread(target=do_chat, daemon=True).start()

    def _on_chat_result(self, reply):
        self.pstate.state = "idle"
        self.pstate.boost(mood=8, affection=5)
        self._set_expression("happy")
        self._say(reply[:120], 4000)
        self.root.after(3000, lambda: self._set_expression("normal"))

    def _on_chat_error(self):
        self.pstate.state = "idle"
        self._set_expression("confused")
        self._say("Oops, can't reach the AI!", 2500)
        self.root.after(2500, lambda: self._set_expression("normal"))

    # ─── MOVEMENT ENGINE (pet-mochi style) ───────────────────────

    def _pick_new_target(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        margin = 50
        self.target_x = random.randint(margin, sw - self.win_w - margin)
        self.target_y = random.randint(margin, sh - self.win_h - margin)
        # Rest before next walk (4-10 seconds at 30fps)
        self.idle_until = self.frame + random.randint(120, 300)

    def _update_movement(self):
        if self.dragging or self.pstate.state in ("sleep", "thinking"):
            return

        # Rest between walks
        if hasattr(self, 'idle_until') and self.frame < self.idle_until:
            return

        dx = self.target_x - self.pos_x
        dy = self.target_y - self.pos_y
        dist = math.sqrt(dx*dx + dy*dy)

        if dist < 10:
            # Reached target - rest then pick new one
            if self.pstate.state != "idle":
                self.pstate.state = "idle"
            self._pick_new_target()
            return

        # Move towards target
        speed = self.move_speed * (0.5 + self.pstate.energy / 200)
        step_x = (dx / dist) * speed
        step_y = (dy / dist) * speed
        self.pos_x += step_x
        self.pos_y += step_y
        self.dir = 1 if dx > 0 else -1
        self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")

        # Update cx, cy for animation frame
        self.cx = self.win_w // 2
        self.cy = self.win_h // 2 - 5

    # ─── MAIN UPDATE LOOP (~30 FPS) ─────────────────────────────

    def _update_loop(self):
        self.frame += 1
        self.pstate.decay()

        # Determine state from mood
        derived = self.pstate.derive_mood()
        if self.pstate.state not in ("thinking",):
            self.pstate.state = derived

        # Auto-sleep
        if self.pstate.state == "sleep" and self.pstate.prev_state != "sleep":
            self._say("Zzz...", 3000)
        self.pstate.prev_state = self.pstate.state

        # Animation frame cycling (vibe-pet style)
        frames = ANIM_FRAMES.get(self.pstate.state, ANIM_FRAMES["idle"])
        self.anim_counter += 1
        if self.anim_counter >= self.anim_speed:
            self.anim_counter = 0
            self.anim_idx = (self.anim_idx + 1) % len(frames)
            self._apply_animation_frame(frames[self.anim_idx])

        # Tail wag
        cx, cy = self.cx, self.cy
        if "tail" in self.parts:
            wag = math.sin(self.frame * 0.08) * 10
            try:
                self.canvas.coords(self.parts["tail"],
                    cx+33, cy+28, cx+52, cy+14+wag,
                    cx+56, cy-8, cx+52, cy-22)
            except:
                pass

        # Subtle breathing
        breath = math.sin(self.frame * 0.05) * 2
        try:
            self.canvas.coords(self.parts["body"],
                cx-35, cy+5-breath, cx+35, cy+62-breath)
        except:
            pass

        # Movement
        self._update_movement()

        self.root.after(33, self._update_loop)

    def _apply_animation_frame(self, frame_num):
        """Apply animation frame - different expressions per frame (vibe-pet style)."""
        if frame_num == 0:
            self._set_expression("normal")
        elif frame_num == 1:
            self._set_expression("happy")
        elif frame_num == 2:
            self._set_expression("surprised")
        elif frame_num == 3:
            self._set_expression("thinking")
        elif frame_num == 4:
            self._set_expression("confused")
        elif frame_num == 5:
            self._set_expression("sleep")
        elif frame_num == 6:
            self._set_expression("sad")
        elif frame_num == 7:
            self._set_expression("confused")
        elif frame_num == 8:
            self._set_expression("happy")
        elif frame_num == 9:
            self._set_expression("surprised")
        elif frame_num == 10:
            self._set_expression("sad")
        elif frame_num == 11:
            self._set_expression("normal")

    # ─── POLLING ─────────────────────────────────────────────────

    def _status_poll(self):
        try:
            with urllib.request.urlopen(f"{API}/api/status", timeout=3) as r:
                data = json.loads(r.read())
                self.pstate.mood = data.get("mood", self.pstate.mood)
        except Exception as ex:
            logger.warning(f"Status poll: {ex}")
        self.root.after(30000, self._status_poll)

    def _notify_poll(self):
        try:
            req = urllib.request.Request(f"{API}/api/integrations/health/notifications", method="POST")
            with urllib.request.urlopen(req, timeout=3) as r:
                result = json.loads(r.read())
                for nudge in result.get("nudges", []):
                    text = nudge.get("text", nudge.get("message", ""))
                    if text and self.pstate.state != "sleep":
                        self._queue_notification(text[:80], 4000)
        except:
            pass
        self.root.after(60000, self._notify_poll)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    persona = sys.argv[1] if len(sys.argv) > 1 else "blanky"
    pet = DesktopPet(persona=persona)
    pet.run()

