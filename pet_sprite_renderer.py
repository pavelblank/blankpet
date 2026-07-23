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

# Animation frame counts (rows 0-8 of sprite sheet)
# These match the valid frame counts, skipping blank frames at the end
ANIMATION_FRAME_COUNTS = {
    "idle": 6,        # Row 0: 6 valid frames (frames 7-8 are blank)
    "walk": 8,        # Row 1: All 8 frames valid
    "jump": 5,        # Row 2: 5 valid frames (frames 6-8 are blank)
    "dance": 6,       # Row 3: 6 valid frames (frames 7-8 are blank)
    "play": 6,        # Row 4: 6 valid frames (frames 7-8 are blank)
    "sleep": 6,       # Row 5: 6 valid frames (frames 7-8 are blank)
    "eat": 6,         # Row 6: 6 valid frames (frames 7-8 are blank)
    "sad": 6,         # Row 7: 6 valid frames (frames 7-8 are blank)
    "work": 6,        # Row 8: 6 valid frames (frames 7-8 are blank)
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
            # Switch character if needed
            if self.last_character != character:
                self.sprite_manager.set_character(character)
                self.last_character = character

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

            # Get frame using animation-specific valid frame count
            # This prevents blank frames from being displayed
            valid_frame_count = ANIMATION_FRAME_COUNTS.get(animation_state, 6)
            frame = frame_num % valid_frame_count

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
