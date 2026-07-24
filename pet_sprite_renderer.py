"""
Pet Sprite Rendering Module
============================
Replaces canvas-drawn character with sprite-based rendering.
Integrates with pet.py's draw_character() function.

Frame counts per animation based on CoPet's sprite sheet analysis.
This prevents blank frames from being displayed.
"""
import logging
from pathlib import Path
from PIL import Image, ImageTk
from sprite_renderer import get_sprite_manager

logger = logging.getLogger("blankpet.pet_sprites")

# Animation frame counts - ALL sprites use same CoPet 8x9 grid format with identical blank frame patterns
# All sprites have same blank frames: row 0 frames 6-7, row 2 frames 6-8, rows 3-8 frames 6-7
ANIMATION_FRAME_COUNTS = {
    "default": {"idle": 6, "walk": 8, "jump": 5, "dance": 6, "play": 6, "sleep": 6, "eat": 6, "sad": 6, "work": 6},
}

class PetSpriteHandler:
    """Handles sprite-based pet rendering for tkinter canvas."""

    def __init__(self):
        self.sprite_manager = get_sprite_manager()
        self.animation_frame = 0
        self.animation_state = "idle"
        self.cached_photo = None
        self.last_character = None

    def render_pet(self, canvas, cx, cy, character: str, mood: str,
                   blinking: bool, sleeping: bool, auto: bool,
                   animation_state: str = "idle", frame_num: int = 0):
        """
        Render pet sprite on canvas.

        Args:
            canvas: Tkinter Canvas object
            cx, cy: Center position
            character: Character name (e.g., "dog", "panda")
            mood: Mood state (happy/sad/sleepy/etc)
            blinking: If pet is blinking
            sleeping: If pet is sleeping
            auto: Autonomous mode
            animation_state: Current animation (idle/walk/jump/etc)
            frame_num: Current frame number
        """
        try:
            # Switch character if needed. Only remember the new name if the
            # manager actually HAS that sheet: set_character() returns False for
            # an unknown character, and the old code recorded the name anyway.
            # The manager kept drawing the previous character while this thought
            # it had switched, so the pet reported "Switched to X!" and carried on
            # showing the old sprite — and never retried, because the guard below
            # then saw last_character == character.
            if self.last_character != character:
                if self.sprite_manager.set_character(character):
                    self.last_character = character
                    self.cached_photo = None  # Clear photo cache on character switch
                else:
                    return False  # let the caller fall back and log it

            sprite = self.sprite_manager.get_current_sprite()
            if not sprite or not sprite.spritesheet:
                # Fallback if sprite not available
                logger.warning(f"Sprite not available for {character}, skipping rendering")
                return False

            # Determine animation row based on state
            animation_map = {
                "idle": 0,
                "walk": 1,
                "jump": 2,
                "dance": 3,
                "play": 4,
                "sleep": 5,
                "eat": 6,
                "sad": 7,
                "work": 8,
            }

            # Use state overrides for special moods
            if sleeping:
                animation_state = "sleep"
            elif mood == "sad":
                animation_state = "sad"
            elif mood == "excited":
                animation_state = "dance"

            row = animation_map.get(animation_state, 0)

            # Get frame using animation frame count (all sprites same CoPet format)
            char_frames = ANIMATION_FRAME_COUNTS.get("default", {})
            valid_frame_count = char_frames.get(animation_state, 6)
            frame = frame_num % valid_frame_count
            # Frame tracing is DEBUG, not INFO: at INFO this single line was ~90% of
            # blankpet.log and grew it by megabytes a day on a 24/7 pet. The frame
            # maths it prints is unchanged — only the log level moved.
            if frame_num % 20 == 0 and logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"[FRAME] char={character}, state={animation_state}, frame_num={frame_num}, valid_count={valid_frame_count}, calculated_frame={frame}")

            img = sprite.get_frame(row, frame)

            # Fallback if frame not available
            if not img:
                logger.warning(f"Frame {frame} of animation '{animation_state}' returned None")
                return False

            # Apply transformations
            img_processed = img.copy()

            # Scale down sprite (50% smaller to fit better)
            scale_factor = 0.5
            new_width = int(sprite.frame_width * scale_factor)
            new_height = int(sprite.frame_height * scale_factor)
            img_processed = img_processed.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Apply opacity for mood (optional)
            if mood == "sad":
                # Darken for sad mood
                img_processed.putalpha(200)

            # Convert to PhotoImage for tkinter
            self.cached_photo = ImageTk.PhotoImage(img_processed)

            # Draw on canvas (centered at cx, cy)
            x = cx - new_width // 2
            y = cy - new_height // 2

            canvas.create_image(x, y, image=self.cached_photo, anchor="nw", tags="pet_sprite")

            return True

        except Exception as e:
            logger.error(f"Failed to render sprite: {e}")
            return False


# Global instance
_handler = None

def get_pet_sprite_handler() -> PetSpriteHandler:
    """Get global sprite handler."""
    global _handler
    if _handler is None:
        _handler = PetSpriteHandler()
    return _handler


def render_pet_sprite(canvas, cx, cy, character: str, mood: str,
                      blinking: bool, sleeping: bool, auto: bool,
                      animation_state: str = "idle", frame_num: int = 0) -> bool:
    """
    Quick function to render pet sprite.

    Returns:
        True if successful, False if sprite not available (fallback to canvas)
    """
    handler = get_pet_sprite_handler()
    return handler.render_pet(canvas, cx, cy, character, mood,
                             blinking, sleeping, auto,
                             animation_state, frame_num)
