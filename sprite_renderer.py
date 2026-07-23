"""
Sprite Renderer for BLANKPET
=============================
Loads sprite sheets from CoPet format and extracts animation frames.
No hallucination - only what's in pet.json + spritesheet.webp exists.
"""
import json
import logging
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from PIL import Image

logger = logging.getLogger("blankpet.sprites")

ASSETS_DIR = Path(__file__).parent / "assets" / "pets"

# Animation row mapping - standard CoPet format (9 rows max)
ANIMATION_MAP = {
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

class SpriteSheet:
    """Loads and manages a single sprite sheet."""

    def __init__(self, character_name: str):
        self.character_name = character_name
        self.character_dir = ASSETS_DIR / character_name
        self.pet_json_path = self.character_dir / "pet.json"
        self.spritesheet_path = self.character_dir / "spritesheet.webp"

        self.metadata = {}
        self.spritesheet = None
        self.frame_width = 192
        self.frame_height = 208
        self.grid_cols = 8
        self.grid_rows = 9
        self.frame_cache = {}

        self._load_metadata()
        self._load_spritesheet()

    def _load_metadata(self):
        """Load pet.json metadata."""
        try:
            if self.pet_json_path.exists():
                with open(self.pet_json_path, 'r', encoding='utf-8') as f:
                    self.metadata = json.load(f)

                # Extract dimensions from metadata
                self.frame_width = self.metadata.get("frameWidth", 192)
                self.frame_height = self.metadata.get("frameHeight", 208)
                self.grid_cols = self.metadata.get("gridColumns", 8)
                self.grid_rows = self.metadata.get("gridRows", 9)

                logger.info(f"Loaded {self.character_name}: {self.frame_width}x{self.frame_height}, "
                           f"grid {self.grid_cols}x{self.grid_rows}")
            else:
                logger.warning(f"No pet.json for {self.character_name}, using defaults")
        except Exception as e:
            logger.warning(f"Failed to load metadata for {self.character_name}: {e}")

    def _load_spritesheet(self):
        """Load spritesheet.webp."""
        try:
            if self.spritesheet_path.exists():
                self.spritesheet = Image.open(self.spritesheet_path).convert("RGBA")
                logger.info(f"Loaded spritesheet for {self.character_name}: {self.spritesheet.size}")
            else:
                logger.error(f"No spritesheet.webp for {self.character_name}")
        except Exception as e:
            logger.error(f"Failed to load spritesheet for {self.character_name}: {e}")

    def get_frame(self, row: int, frame: int) -> Optional[Image.Image]:
        """Extract a single frame from the grid.

        Args:
            row: Animation row (0-8)
            frame: Frame number within row (0-7 typically)

        Returns:
            PIL Image of the frame, or None if invalid
        """
        if not self.spritesheet or row < 0 or row >= self.grid_rows or frame < 0:
            return None

        # Cache key
        cache_key = (row, frame)
        if cache_key in self.frame_cache:
            return self.frame_cache[cache_key]

        # Extract frame coordinates
        x = frame * self.frame_width
        y = row * self.frame_height

        # Bounds check
        if x + self.frame_width > self.spritesheet.width or y + self.frame_height > self.spritesheet.height:
            logger.warning(f"Frame ({row}, {frame}) out of bounds for {self.character_name}")
            return None

        # Crop and cache
        frame_img = self.spritesheet.crop((x, y, x + self.frame_width, y + self.frame_height))
        self.frame_cache[cache_key] = frame_img
        return frame_img

    def get_animation_frames(self, animation: str, num_frames: int = 8) -> List[Optional[Image.Image]]:
        """Get all frames for an animation.

        Args:
            animation: Animation name (e.g., "walk", "jump")
            num_frames: Number of frames in this animation row

        Returns:
            List of PIL Images
        """
        row = ANIMATION_MAP.get(animation, 0)
        return [self.get_frame(row, i) for i in range(num_frames)]

    def get_frame_for_action(self, action: str, frame_number: int) -> Optional[Image.Image]:
        """Get a specific frame for an action."""
        row = ANIMATION_MAP.get(action, 0)
        return self.get_frame(row, frame_number)


class SpriteManager:
    """Manages all available sprite sheets and current selection."""

    def __init__(self):
        self.sprites: Dict[str, SpriteSheet] = {}
        self.current_character = None
        self._load_all_sprites()

    def _load_all_sprites(self):
        """Scan assets/pets and load all available sprites."""
        if not ASSETS_DIR.exists():
            logger.error(f"Assets directory not found: {ASSETS_DIR}")
            return

        for char_dir in ASSETS_DIR.iterdir():
            if char_dir.is_dir():
                try:
                    sheet = SpriteSheet(char_dir.name)
                    if sheet.spritesheet is not None:
                        self.sprites[char_dir.name] = sheet
                except Exception as e:
                    logger.warning(f"Failed to load {char_dir.name}: {e}")

        logger.info(f"Loaded {len(self.sprites)} sprite sheets: {list(self.sprites.keys())}")

    def set_character(self, character_name: str) -> bool:
        """Switch to a different character."""
        if character_name in self.sprites:
            self.current_character = character_name
            logger.info(f"Switched to character: {character_name}")
            return True
        else:
            logger.warning(f"Character not found: {character_name}")
            return False

    def get_current_sprite(self) -> Optional[SpriteSheet]:
        """Get the current sprite sheet."""
        if self.current_character and self.current_character in self.sprites:
            return self.sprites[self.current_character]
        return None

    def get_frame(self, action: str, frame_number: int) -> Optional[Image.Image]:
        """Get a frame from the current sprite."""
        sprite = self.get_current_sprite()
        if sprite:
            return sprite.get_frame_for_action(action, frame_number)
        return None

    def list_characters(self) -> List[str]:
        """List all available characters."""
        return sorted(self.sprites.keys())


# Global instance
_sprite_manager = None

def get_sprite_manager() -> SpriteManager:
    """Get the global sprite manager instance."""
    global _sprite_manager
    if _sprite_manager is None:
        _sprite_manager = SpriteManager()
        # Set first available as default
        chars = _sprite_manager.list_characters()
        if chars:
            _sprite_manager.set_character(chars[0])
    return _sprite_manager
