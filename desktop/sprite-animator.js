/**
 * BLANKPET Sprite Animator — Canvas-based 9-State Animation
 * ==========================================================
 * Ported from tiny-roommate's sprite.js to work with
 * the SVG-based desktop overlay as a hybrid system.
 * 
 * 9-state sprite sheet: idle, walk, looking_around, sleep, work,
 * playful, happy, sad, drag (8 columns × 9 rows)
 */

// ─── Sprite Sheet Configuration ───
const FRAME_W = 128;
const FRAME_H = 128;
const COLS = 8;
const ROWS = 9;
const SHEET_FPS = 6;
const FRAME_BLEED_PAD = 1;

// ─── 9-State Definitions ───
const SPRITE_STATES = {
  idle:           { row: 0, frames: 8, loop: true },
  walk:           { row: 1, frames: 8, loop: true },
  looking_around: { row: 2, frames: 8, loop: true },
  sleep:          { row: 3, frames: 8, loop: true },
  work:           { row: 4, frames: 8, loop: true },
  playful:        { row: 5, frames: 8, loop: false },
  happy:          { row: 6, frames: 8, loop: false },
  sad:            { row: 7, frames: 8, loop: true },
  drag:           { row: 8, frames: 8, loop: true },
  // Aliases
  talk:           { row: 2, frames: 8, loop: true },
  sick:           { row: 7, frames: 8, loop: true },
  celebrate:      { row: 6, frames: 8, loop: false },
  thinking:       { row: 4, frames: 6, loop: true },
  waving:         { row: 6, frames: 4, loop: false },
  jumping:        { row: 5, frames: 5, loop: false },
  running:        { row: 1, frames: 6, loop: true },
  review:         { row: 4, frames: 6, loop: true },
  failed:         { row: 7, frames: 8, loop: true },
  waiting:        { row: 3, frames: 6, loop: true },
};

// ─── Emotion Overlays ───
const EMOTION_EMOJIS = {
  'loading-bubble': '💭',
  'sparkle': '✨',
  'smoke': '💨',
  'heart': '❤️',
  'question-mark': '❓',
};

class SpriteAnimator {
  /**
   * Create a sprite animator from a sprite sheet image.
   * @param {HTMLCanvasElement} canvas - Target canvas element
   * @param {string} imageSrc - Path to sprite sheet PNG
   * @param {Object} options - { scale, initialState, edgeClear }
   */
  constructor(canvas, imageSrc, options = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.image = new Image();
    this.image.src = imageSrc;
    this.loaded = false;
    this.state = options.initialState || 'idle';
    this.frame = 0;
    this.lastFrameTime = 0;
    this.onFinish = null;
    this.scale = typeof options.scale === 'number' ? options.scale : 1.5;
    this.edgeClear = Math.max(0, Math.floor(
      typeof options.edgeClear === 'number' ? options.edgeClear : 0
    ));
    this.frameCache = [];
    this.blinkTimer = 0;
    this.isBlinking = false;

    this.canvas.width = FRAME_W * this.scale;
    this.canvas.height = FRAME_H * this.scale;

    this.image.onload = () => {
      this.buildFrameCache();
      this.loaded = true;
    };
  }

  /**
   * Set the current animation state.
   * @param {string} name - State name from SPRITE_STATES
   * @param {Function|null} onFinish - Callback when non-looping animation ends
   */
  setState(name, onFinish = null) {
    if (!SPRITE_STATES[name]) return;
    if (name === this.state && SPRITE_STATES[name].loop) return;
    this.state = name;
    this.frame = 0;
    this.lastFrameTime = 0;
    this.onFinish = onFinish;
  }

  /**
   * Update the animation (call every frame).
   * @param {number} timestamp - requestAnimationFrame timestamp
   */
  update(timestamp) {
    if (!this.loaded) return;

    const stateInfo = SPRITE_STATES[this.state];
    if (!stateInfo) return;

    // Frame advancement
    if (timestamp - this.lastFrameTime > 1000 / SHEET_FPS) {
      this.lastFrameTime = timestamp;
      this.frame++;

      if (this.frame >= stateInfo.frames) {
        if (stateInfo.loop) {
          this.frame = 0;
        } else {
          this.frame = stateInfo.frames - 1;
          if (this.onFinish) {
            const cb = this.onFinish;
            this.onFinish = null;
            cb();
          }
        }
      }
    }

    // Blinking logic (occasional blink during idle/sleep)
    this.blinkTimer++;
    if (this.state === 'idle' && !this.isBlinking && Math.random() < 0.002) {
      this.isBlinking = true;
      this.blinkTimer = 0;
    }
    if (this.isBlinking && this.blinkTimer > 6) {
      this.isBlinking = false;
    }

    // Clear and draw
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.ctx.imageSmoothingEnabled = true;
    this.ctx.imageSmoothingQuality = 'high';

    const frameImage = this.frameCache[stateInfo.row] && this.frameCache[stateInfo.row][this.frame];
    if (!frameImage) return;

    this.ctx.drawImage(
      frameImage,
      FRAME_BLEED_PAD, FRAME_BLEED_PAD, FRAME_W, FRAME_H,
      0, 0, FRAME_W * this.scale, FRAME_H * this.scale
    );
  }

  /**
   * Set the rendering scale.
   * @param {number} newScale - Scale factor (1.0 = original size)
   */
  setScale(newScale) {
    this.scale = newScale;
    this.canvas.width = FRAME_W * this.scale;
    this.canvas.height = FRAME_H * this.scale;
  }

  /**
   * Get current rendered size.
   * @returns {{ width: number, height: number }}
   */
  getSize() {
    return { width: FRAME_W * this.scale, height: FRAME_H * this.scale };
  }

  /**
   * Build the frame cache by extracting individual frames from the sheet.
   */
  buildFrameCache() {
    this.frameCache = [];

    for (let row = 0; row < ROWS; row++) {
      const frames = [];
      for (let col = 0; col < COLS; col++) {
        frames.push(this.extractFrame(col, row));
      }
      this.frameCache.push(frames);
    }
  }

  /**
   * Extract a single frame from the sprite sheet.
   * @param {number} col - Column index
   * @param {number} row - Row index
   * @returns {HTMLCanvasElement} Extracted frame canvas
   */
  extractFrame(col, row) {
    const sx = col * FRAME_W;
    const sy = row * FRAME_H;
    const canvas = document.createElement('canvas');
    const size = FRAME_W + FRAME_BLEED_PAD * 2;
    canvas.width = size;
    canvas.height = FRAME_H + FRAME_BLEED_PAD * 2;

    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;

    // Center frame
    ctx.drawImage(
      this.image,
      sx, sy, FRAME_W, FRAME_H,
      FRAME_BLEED_PAD, FRAME_BLEED_PAD, FRAME_W, FRAME_H
    );

    // Extrude edges to prevent sampling artifacts
    ctx.drawImage(this.image, sx, sy, 1, FRAME_H, 0, FRAME_BLEED_PAD, FRAME_BLEED_PAD, FRAME_H);
    ctx.drawImage(this.image, sx + FRAME_W - 1, sy, 1, FRAME_H, FRAME_BLEED_PAD + FRAME_W, FRAME_BLEED_PAD, FRAME_BLEED_PAD, FRAME_H);
    ctx.drawImage(this.image, sx, sy, FRAME_W, 1, FRAME_BLEED_PAD, 0, FRAME_W, FRAME_BLEED_PAD);
    ctx.drawImage(this.image, sx, sy + FRAME_H - 1, FRAME_W, 1, FRAME_BLEED_PAD, FRAME_BLEED_PAD + FRAME_H, FRAME_W, FRAME_BLEED_PAD);

    // Corners
    ctx.drawImage(this.image, sx, sy, 1, 1, 0, 0, FRAME_BLEED_PAD, FRAME_BLEED_PAD);
    ctx.drawImage(this.image, sx + FRAME_W - 1, sy, 1, 1, FRAME_BLEED_PAD + FRAME_W, 0, FRAME_BLEED_PAD, FRAME_BLEED_PAD);
    ctx.drawImage(this.image, sx, sy + FRAME_H - 1, 1, 1, 0, FRAME_BLEED_PAD + FRAME_H, FRAME_BLEED_PAD, FRAME_BLEED_PAD);
    ctx.drawImage(this.image, sx + FRAME_W - 1, sy + FRAME_H - 1, 1, 1, FRAME_BLEED_PAD + FRAME_W, FRAME_BLEED_PAD + FRAME_H, FRAME_BLEED_PAD, FRAME_BLEED_PAD);

    this.clearFrameEdges(ctx);
    return canvas;
  }

  clearFrameEdges(ctx) {
    if (!this.edgeClear) return;
    const border = Math.min(this.edgeClear, Math.floor(FRAME_W / 2), Math.floor(FRAME_H / 2));
    const x = FRAME_BLEED_PAD;
    const y = FRAME_BLEED_PAD;
    ctx.clearRect(x, y, FRAME_W, border);
    ctx.clearRect(x, y + FRAME_H - border, FRAME_W, border);
    ctx.clearRect(x, y, border, FRAME_H);
    ctx.clearRect(x + FRAME_W - border, y, border, FRAME_H);
  }

  /**
   * Check if sprite sheet is loaded and ready.
   * @returns {boolean}
   */
  isReady() {
    return this.loaded;
  }

  /**
   * Get current state info.
   * @returns {Object} Current state definition
   */
  getCurrentState() {
    return SPRITE_STATES[this.state] || SPRITE_STATES.idle;
  }
}

// ─── SVG Fallback Animator ───
// When no sprite sheet is avai
