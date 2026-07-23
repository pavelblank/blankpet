/**
 * BLANKPET Renderer v2 — Enhanced Desktop Overlay
 * =================================================
 * 9-State Sprite Animation (from tiny-roommate)
 * Layered Animation States (from CoPet)
 * Mood/Emotion System (from xiaodouding + pet-mochi)
 * Interaction Counters (from CoPet petInteractionCounters.ts)
 */

const SPRITE_STATES = {
  idle: { row: 0, frames: 6, loop: true },
  walk: { row: 1, frames: 8, loop: true },
  looking_around: { row: 2, frames: 8, loop: true },
  sleep: { row: 3, frames: 8, loop: true },
  work: { row: 4, frames: 8, loop: true },
  playful: { row: 5, frames: 8, loop: false },
  happy: { row: 6, frames: 8, loop: false },
  sad: { row: 7, frames: 8, loop: true },
  drag: { row: 8, frames: 8, loop: true },
  talk: { row: 2, frames: 8, loop: true },
  celebrate: { row: 6, frames: 8, loop: false },
  thinking: { row: 4, frames: 6, loop: true },
  waving: { row: 6, frames: 4, loop: false },
  jumping: { row: 5, frames: 5, loop: false },
  running: { row: 1, frames: 6, loop: true },
  review: { row: 4, frames: 6, loop: true },
  failed: { row: 7, frames: 8, loop: true },
  waiting: { row: 3, frames: 6, loop: true },
};

const EMOTION_OVERLAYS = { 'loading-bubble': '💭', 'sparkle': '✨', 'smoke': '💨', 'heart': '❤️', 'question-mark': '❓' };

let interactionCounters = { click: 0, doubleClick: 0, petted: 0, pettedSlow: 0 };
try { const s = localStorage.getItem('blankpet_counters'); if (s) interactionCounters = { ...interactionCounters, ...JSON.parse(s) }; } catch(e) {}
function bumpCounter(k) { interactionCounters[k] = (interactionCounters[k] || 0) + 1; try { localStorage.setItem('blankpet_counters', JSON.stringify(interactionCounters)); } catch(e) {} }

const PET_STATES = { mood: 70, energy: 80, hunger: 30, affection: 50, health: 90 };
const DECAY = { mood: -0.5, energy: -0.3, hunger: 0.2, affection: -0.1 };
function clamp(v) { return Math.max(0, Math.min(100, Math.round(v))); }
function decayStats() { for (const [k, v] of Object.entries(DECAY)) PET_STATES[k] = clamp(PET_STATES[k] + v); }
function boostStats(action) {
  const fx = { pet: { mood: 10, affection: 8, energy: -2 }, click: { mood: 5, affection: 3 }, double_click: { mood: 15, affection: 10, energy: -5 }, chat: { mood: 8, affection: 5, energy: -3 }, play: { mood: 12, energy: -10, affection: 5 }, feed: { hunger: -30, mood: 5 }, celebrate: { mood: 20, affection: 8, energy: -8 } }[action] || { mood: 3 };
  for (const [k, v] of Object.entries(fx)) if (k in PET_STATES) PET_STATES[k] = clamp(PET_STATES[k] + v);
}
function computeEmotion() {
  const { mood: m, energy: e, hunger: h, affection: a } = PET_STATES;
  if (e < 20) return 'sleepy'; if (m > 70 && a > 70) return 'love'; if (m > 80 && e > 60) return 'excited';
  if (m > 60) return 'happy'; if (m < 30) return 'sad'; if (h > 70) return 'hungry'; return 'neutral';
}
function computeState() {
  const { mood: m, energy: e, hunger: h } = PET_STATES;
  if (e < 15) return 'sleep'; if (h > 85 || m < 25) return 'sad';
  const em = computeEmotion(); if (em === 'happy' || em === 'excited') return 'happy';
  if (em === 'love') return 'waving'; if (e < 30) return 'sleep'; return 'idle';
}

class BlankPetRenderer {
  constructor() {
    this.apiUrl = 'http://127.0.0.1:8010';
    this.container = document.getElementById('pet-container');
    this.sprite = document.getElementById('pet-sprite');
    this.bubble = document.getElementById('speech-bubble');
    this.chatInput = document.getElementById('chat-input');
    this.statusFill = document.getElementById('status-fill');
    this.emotionOverlay = document.getElementById('emotion-overlay');
    this.moodIndicators = document.querySelectorAll('#mood-indicator span');
    this.sparkle = document.getElementById('sparkle');
    this.tail = document.getElementById('tail');
    this.statMood = document.getElementById('stat-mood');
    this.statEnergy = document.getElementById('stat-energy');
    this.statHunger = document.getElementById('stat-hunger');
    this.state = 'idle'; this.isDragging = false; this.isSleeping = false; this.llmBusy = false;
    this.dragOffsetX = 0; this.dragOffsetY = 0; this.bubbleTimer = null; this.emotionTimer = null;
    this.petX = 20; this.petY = 20; this.cursorX = 0; this.cursorY = 0; this.lastActivityAtMs = Date.now();
    this.animFrame = 0; this.animCounter = 0; this.animSpeed = 6;
    this.layers = { base: 'idle', agent: 'none', input: 'idle', motion: 'anchored', emotion: 'none' };
    this.cooldowns = { click: 0, doubleClick: 0, petted: 0 };
    this.init();
  }
  init() {
    this.loadPosition(); this.setupEventListeners(); this.startIdleLoop(); this.startMoodDecay();
    this.startStatusPolling(); this.setupCursorTracking(); this.startAnimationLoop();
    this.showBubble('Hey there! I\'m your BLANKPET!', 3000); this.setState('idle');
  }
  composeLayers() {
    const l = this.layers;
    if (l.motion === 'dragging') return 'drag';
    if (l.agent === 'hurt') return 'failed';
    if (l.agent === 'thinking') return 'thinking';
    if (l.agent === 'celebrating') return 'celebrate';
    if (l.input !== 'idle') {
      const map = { looking: 'looking_around', tilting: 'waiting', happy: 'happy', surprised: 'waving', petted: 'jumping', pettedSlow: 'waiting', failed: 'failed' };
      return map[l.input] || 'idle';
    }
    if (l.agent !== 'none') {
      const map = { editing: 'running', inspecting: 'review', awaitingApproval: 'waiting' };
      return map[l.agent] || 'idle';
    }
    return computeState();
  }
  setState(newState) {
    this.state = newState; this.container.className = '';
    const stateMap = {
      idle: ['anim-float', 'normalEyes', 'normalMouth'],
      thinking: ['anim-pulse', 'thinkingEyes', 'thinkingMouth'],
      happy: ['anim-bounce', 'happyEyes', 'happyMouth'],
      sleep: ['anim-sleep', 'sleepEyes', 'sleepMouth'],
      confused: ['anim-shake', 'confusedEyes', 'confusedMouth'],
      celebrate: ['anim-celebrate', 'happyEyes', 'bigMouth'],
      sad: ['anim-float', 'sadEyes', 'sadMouth'],
      walk: ['anim-float', 'normalEyes', 'normalMouth'],
      looking_around: ['anim-float', 'normalEyes', 'normalMouth'],
      talk: ['anim-float', 'normalEyes', 'normalMouth'],
      work: ['anim-pulse', 'thinkingEyes', 'thinkingMouth'],
      playful: ['anim-bounce', 'happyEyes', 'happyMouth'],
      drag: ['anim-float', 'normalEyes', 'normalMouth'],
      running: ['anim-float', 'normalEyes', 'normalMouth'],
      review: ['anim-pulse', 'thinkingEyes', 'thinkingMouth'],
      failed: ['anim-shake', 'sadEyes', 'sadMouth'],
      waiting: ['anim-pulse', 'thinkingEyes', 'thinkingMouth'],
      waving: ['anim-bounce', 'happyEyes', 'happyMouth'],
      jumping: ['anim-bounce', 'happyEyes', 'happyMouth'],
    };
    const cfg = stateMap[newState] || stateMap.idle;
    this.sprite.classList.add(cfg[0]);
    this[cfg[1]](); this[cfg[2]]();
    if (newState === 'happy' || newState === 'celebrate' || newState === 'waving' || newState === 'jumping') this.showSparkle();
    if (newState !== 'sleep') { this.container.classList.remove('sleeping'); this.isSleeping = false; }
    if (newState === 'sleep') { this.container.classList.add('sleeping'); this.isSleeping = true; }
    this.updateMoodIndicators();
  }
  normalEyes() { document.getElementById('left-pupil').setAttribute('cx', '49'); document.getElementById('right-pupil').setAttribute('cx', '73'); }
  happyEyes() { document.getElementById('left-eye').setAttribute('rx', '3'); document.getElementById('right-eye').setAttribute('rx', '3'); document.getElementById('left-eye').setAttribute('ry', '3'); document.getElementById('right-eye').setAttribute('ry', '3'); }
  thinkingEyes() { document.getElementById('left-pupil').setAttribute('cx', '51'); document.getElementById('right-pupil').setAttribute('cx', '75'); }
  sleepEyes() { document.getElementById('left-eye').setAttribute('rx', '6'); document.getElementById('right-eye').setAttribute('rx', '6'); document.getElementById('left-eye').setAttribute('ry', '1.5'); document.getElementById('right-eye').setAttribute('ry', '1.5'); }
  confusedEyes() { document.getElementById('left-pupil').setAttribute('cx', '52'); document.getElementById('right-pupil').setAttribute('cx', '70'); }
  sadEyes() { document.getElementById('left-pupil').setAttribute('cy', '39'); document.getElementById('right-pupil').setAttribute('cy', '39'); }
  // Mouth states
  normalMouth() { document.getElementById('mouth').setAttribute('d', 'M 52 48 Q 60 54 68 48'); }
  happyMouth() { document.getElementById('mouth').setAttribute('d', 'M 50 47 Q 60 56 70 47'); }
  thinkingMouth() { document.getElementById('mouth').setAttribute('d', 'M 55 50 L 65 50'); }
  sleepMouth() { document.getElementById('mouth').setAttribute('d', 'M 54 49 Q 60 51 66 49'); }
  confusedMouth() { document.getElementById('mouth').setAttribute('d', 'M 53 50 Q 60 48 67 51'); }
  sadMouth() { document.getElementById('mouth').setAttribute('d', 'M 53 52 Q 60 48 67 52'); }
  bigMouth() { document.getElementById('mouth').setAttribute('d', 'M 48 46 Q 60 58 72 46'); }

  // Sparkle effect
  showSparkle() {
    const sp = this.sparkle;
    if (!sp) return;
    sp.setAttribute('opacity', '1');
    setTimeout(() => sp.setAttribute('opacity', '0'), 600);
  }

  // Tail wag
  wagTail() {
    if (this.isSleeping) return;
    const t = this.tail;
    if (!t) return;
    const now = Date.now();
    const angle = Math.sin(now / 200) * 8;
    t.setAttribute('transform', `rotate(${angle} 90 68)`);
  }

  // Show speech bubble
  showBubble(text, duration = 3000) {
    if (!this.bubble) return;
    this.bubble.textContent = text;
    this.bubble.classList.add('show');
    clearTimeout(this.bubbleTimer);
    this.bubbleTimer = setTimeout(() => this.bubble.classList.remove('show'), duration);
  }

  // Show emotion overlay
  showEmotion(emoji) {
    if (!this.emotionOverlay) return;
    this.emotionOverlay.textContent = emoji;
    this.emotionOverlay.className = 'show';
    clearTimeout(this.emotionTimer);
    this.emotionTimer = setTimeout(() => this.emotionOverlay.className = '', 1500);
  }

  // Update mood indicators
  updateMoodIndicators() {
    const mood = PET_STATES.mood;
    this.moodIndicators.forEach((span, i) => {
      const threshold = [30, 60, 80][i];
      span.style.opacity = mood > threshold ? '1' : '0.2';
    });
    if (this.statMood) this.statMood.textContent = 'Mood: ' + PET_STATES.mood;
    if (this.statEnergy) this.statEnergy.textContent = 'Energy: ' + PET_STATES.energy;
    if (this.statHunger) this.statHunger.textContent = 'Hunger: ' + PET_STATES.hunger;
    if (this.statusFill) this.statusFill.style.width = PET_STATES.mood + '%';
  }

  // Idle loop - auto state changes
  startIdleLoop() {
    setInterval(() => {
      if (this.isSleeping) return;
      const elapsed = Date.now() - this.lastActivityAtMs;
      if (elapsed > 10000) {
        const newState = computeState();
        if (newState !== this.state) this.setState(newState);
      }
    }, 5000);
  }

  // Mood decay loop
  startMoodDecay() {
    setInterval(() => {
      decayStats();
      this.layers.base = computeState();
      const composed = this.composeLayers();
      if (composed !== this.state) this.setState(composed);
      this.updateMoodIndicators();
    }, 30000);
  }

  // Status polling - sync with server
  startStatusPolling() {
    setInterval(async () => {
      try {
        const r = await fetch(this.apiUrl + '/api/status');
        const data = await r.json();
        if (data.memory) {
          // Update from server if available
        }
      } catch (e) { /* server offline */ }
    }, 10000);
  }

  // Animation loop
  startAnimationLoop() {
    const loop = () => {
      this.animCounter++;
      if (this.animCounter >= this.animSpeed) {
        this.animCounter = 0;
        this.animFrame++;
      }
      this.wagTail();
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  // Cursor tracking
  setupCursorTracking() {
    document.addEventListener('mousemove', (e) => {
      this.cursorX = e.clientX;
      this.cursorY = e.clientY;
    });
  }

  // Event listeners
  setupEventListeners() {
    let mouseDownPos = null;
    let lastClickTime = 0;

    this.container.addEventListener('mousedown', (e) => {
      mouseDownPos = { x: e.clientX, y: e.clientY };
      this.isDragging = false;
    });

    document.addEventListener('mouseup', (e) => {
      if (this.isDragging) {
        this.isDragging = false;
        this.container.classList.remove('dragging');
        this.savePosition();
        return;
      }
      mouseDownPos = null;
    });

    document.addEventListener('mouseleave', () => {
      mouseDownPos = null;
      if (this.isDragging) {
        this.isDragging = false;
        this.container.classList.remove('dragging');
        this.layers.motion = 'anchored';
      }
    });

    this.container.addEventListener('mousemove', (e) => {
      if (!mouseDownPos) return;
      const dx = e.clientX - mouseDownPos.x;
      const dy = e.clientY - mouseDownPos.y;
      if (Math.abs(dx) > 5 || Math.abs(dy) > 5) {
        this.isDragging = true;
        this.container.classList.add('dragging');
        this.container.style.transform = `translate(${dx}px, ${dy}px) scale(0.95)`;
        this.layers.motion = 'dragging';
      }
    });

    this.container.addEventListener('click', (e) => {
      const now = Date.now();
      if (now - lastClickTime < 300) return; // debounce
      lastClickTime = now;
      this.lastActivityAtMs = now;
      bumpCounter('click');
      boostStats('click');
      this.showBubble('Hey! 😊');
      this.setState('happy');
      setTimeout(() => this.setState(computeState()), 2000);
    });

    this.container.addEventListener('dblclick', (e) => {
      e.preventDefault();
      this.lastActivityAtMs = Date.now();
      bumpCounter('doubleClick');
      boostStats('double_click');
      this.showEmotion('❤️');
      this.showBubble('hehe~ 😊');
      this.setState('celebrate');
      setTimeout(() => this.setState(computeState()), 2500);
    });

    // Chat input — the assistant brain
    if (this.chatInput) {
      // Click anywhere on pet to open chat
      this.container.addEventListener('contextmenu', (e) => {
        e.preventDefault();
        this.chatInput.classList.add('show');
        this.chatInput.focus();
      });

      // Click to open chat (left click)
      this.container.addEventListener('click', (e) => {
        const now = Date.now();
        if (now - lastClickTime < 300) return;
        lastClickTime = now;
        this.lastActivityAtMs = now;
        bumpCounter('click');
        boostStats('click');
        // Show chat input on click
        this.chatInput.classList.add('show');
        this.chatInput.focus();
        this.showBubble('What can I do for you? 💬');
        this.setState('happy');
        setTimeout(() => this.setState(computeState()), 2000);
      });

      this.chatInput.addEventListener('keydown', async (e) => {
        if (e.key === 'Enter' && this.chatInput.value.trim()) {
          const msg = this.chatInput.value.trim();
          this.chatInput.value = '';
          this.chatInput.classList.remove('show');
          this.lastActivityAtMs = Date.now();
          bumpCounter('petted');
          boostStats('chat');
          this.setState('thinking');
          await this.handleCommand(msg);
        }
        if (e.key === 'Escape') {
          this.chatInput.classList.remove('show');
          this.chatInput.value = '';
        }
      });
    }
  }

  // === ASSISTANT BRAIN: Parse commands and execute actions ===
  async handleCommand(msg) {
    const lower = msg.toLowerCase();

    // === ADD TASK ===
    if (lower.startsWith('add task ') || lower.startsWith('new task ') || lower.startsWith('todo ') || lower.startsWith('task ')) {
      const title = msg.replace(/^(add task|new task|todo|task)\s*/i, '').trim();
      if (!title) { this.showBubble('What task should I add? 📝', 3000); return; }
      this.showBubble('Adding task... 📝', 2000);
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/todo', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title, priority: 3, category: 'general' })
        });
        const data = await r.json();
        if (data.success) {
          this.showBubble(`Task added: "${title}" ✅`, 4000);
          this.showEmotion('✅');
          boostStats('celebrate');
          this.setState('happy');
        } else {
          this.showBubble('Failed to add task 😕', 3000);
          this.setState('sad');
        }
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === ADD REMINDER ===
    if (lower.startsWith('remind me ') || lower.startsWith('reminder ') || lower.startsWith('remind ')) {
      const text = msg.replace(/^(remind me|reminder|remind)\s*/i, '').trim();
      if (!text) { this.showBubble('Remind you of what? ⏰', 3000); return; }
      this.showBubble('Setting reminder... ⏰', 2000);
      const now = Math.floor(Date.now() / 1000) + 900; // 15 min from now
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/reminder', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: text, time: now, priority: 3, category: 'general' })
        });
        const data = await r.json();
        if (data.success) {
          this.showBubble(`Reminder set: "${text}" ⏰`, 4000);
          this.showEmotion('⏰');
          boostStats('celebrate');
          this.setState('happy');
        } else {
          this.showBubble('Failed to set reminder 😕', 3000);
        }
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === ADD CALENDAR EVENT ===
    if (lower.startsWith('add event ') || lower.startsWith('new event ') || lower.startsWith('schedule ') || lower.startsWith('event ')) {
      const title = msg.replace(/^(add event|new event|schedule|event)\s*/i, '').trim();
      if (!title) { this.showBubble('What event should I add? 📅', 3000); return; }
      this.showBubble('Adding event... 📅', 2000);
      const now = Math.floor(Date.now() / 1000) + 3600; // 1 hour from now
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/calendar', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title, start_time: now, category: 'event' })
        });
        const data = await r.json();
        if (data.success) {
          this.showBubble(`Event added: "${title}" 📅`, 4000);
          this.showEmotion('📅');
          boostStats('celebrate');
          this.setState('happy');
        } else {
          this.showBubble('Failed to add event 😕', 3000);
        }
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === LOG WATER ===
    if (lower.includes('water') || lower.includes('drink')) {
      this.showBubble('Logging water 💧', 2000);
      try {
        await fetch(this.apiUrl + '/api/integrations/health/water?glasses=1', { method: 'POST' });
        this.showBubble('Water logged! Stay hydrated! 💧', 3000);
        boostStats('celebrate');
        this.setState('happy');
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === LOG EXERCISE ===
    if (lower.includes('exercise') || lower.includes('workout') || lower.includes('gym')) {
      this.showBubble('Logging exercise 🏃', 2000);
      try {
        await fetch(this.apiUrl + '/api/integrations/health/exercise?minutes=15', { method: 'POST' });
        this.showBubble('Exercise logged! Keep moving! 🏃', 3000);
        boostStats('celebrate');
        this.setState('happy');
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === ADD CONTACT ===
    if (lower.startsWith('add contact ') || lower.startsWith('new contact ') || lower.startsWith('contact ')) {
      const name = msg.replace(/^(add contact|new contact|contact)\s*/i, '').trim();
      if (!name) { this.showBubble('Who should I add? 👤', 3000); return; }
      this.showBubble(`Adding ${name}... 👤`, 2000);
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/social/contact', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, relationship: 'friend', birthday: '', notes: '' })
        });
        const data = await r.json();
        if (data.success) {
          this.showBubble(`Contact added: ${name} 👤`, 4000);
          this.setState('happy');
        } else {
          this.showBubble('Failed to add contact 😕', 3000);
        }
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === GET BRIEFING ===
    if (lower.includes('briefing') || lower.includes('morning') || lower.includes('evening') || lower.includes('summary')) {
      const moment = lower.includes('evening') ? 'evening' : 'morning';
      this.showBubble(`Getting ${moment} briefing... 📋`, 2000);
      try {
        const r = await fetch(this.apiUrl + `/api/integrations/briefing/${moment}`);
        const text = await r.text();
        const short = text.substring(0, 120) + (text.length > 120 ? '...' : '');
        this.showBubble(short, 6000);
        this.setState('happy');
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 6000);
      return;
    }

    // === LIST TASKS ===
    if (lower.includes('show tasks') || lower.includes('my tasks') || lower.includes('list tasks') || lower.includes('what tasks')) {
      this.showBubble('Checking tasks... 📋', 2000);
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/modules/todo');
        const data = await r.json();
        const pending = (data.tasks || []).filter(t => !t.completed);
        if (pending.length === 0) {
          this.showBubble('No pending tasks! 🎉', 3000);
        } else {
          const list = pending.slice(0, 3).map(t => t.title).join(', ');
          this.showBubble(`${pending.length} tasks: ${list}${pending.length > 3 ? '...' : ''}`, 5000);
        }
        this.setState('happy');
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === LIST REMINDERS ===
    if (lower.includes('show reminders') || lower.includes('my reminders') || lower.includes('list reminders') || lower.includes('what reminders')) {
      this.showBubble('Checking reminders... ⏰', 2000);
      try {
        const r = await fetch(this.apiUrl + '/api/integrations/upcoming?limit=20');
        const data = await r.json();
        const reminders = Array.isArray(data) ? data.filter(i => i.title) : [];
        if (reminders.length === 0) {
          this.showBubble('No upcoming reminders! ✨', 3000);
        } else {
          const list = reminders.slice(0, 3).map(r => r.title).join(', ');
          this.showBubble(`${reminders.length} items: ${list}`, 5000);
        }
        this.setState('happy');
      } catch (err) {
        this.showBubble('Server offline 📡', 3000);
      }
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === FEED ===
    if (lower.includes('feed') || lower.includes('food') || lower.includes('hungry')) {
      this.showBubble('Nom nom! 🍕', 2000);
      boostStats('feed');
      this.setState('happy');
      setTimeout(() => this.showBubble('Yummy! Hunger gone! 😋', 3000), 2000);
      setTimeout(() => this.setState(computeState()), 5000);
      return;
    }

    // === PLAY ===
    if (lower.includes('play') || lower.includes('fun') || lower.includes('game')) {
      this.showBubble('Yay! Let\'s play! 🎮', 2000);
      boostStats('play');
      this.setState('playful');
      setTimeout(() => this.showBubble('That was fun! 🎉', 3000), 3000);
      setTimeout(() => this.setState(computeState()), 5000);
      return;
    }

    // === REST ===
    if (lower.includes('rest') || lower.includes('sleep') || lower.includes('nap') || lower.includes('tired')) {
      this.showBubble('Taking a nap... 💤', 2000);
      boostStats('rest');
      this.setState('sleep');
      setTimeout(() => this.showBubble('Feeling refreshed! ⚡', 3000), 8000);
      setTimeout(() => this.setState('idle'), 11000);
      return;
    }

    // === STATUS ===
    if (lower.includes('how are you') || lower.includes('status') || lower.includes('feeling')) {
      const mood = PET_STATES.mood;
      const energy = PET_STATES.energy;
      let feel = 'neutral';
      if (mood > 70) feel = 'great';
      else if (mood > 50) feel = 'good';
      else if (mood > 30) feel = 'okay';
      else feel = 'not so good';
      this.showBubble(`Mood: ${mood}/100 (${feel}), Energy: ${energy}/100`, 4000);
      this.setState('happy');
      setTimeout(() => this.setState(computeState()), 4000);
      return;
    }

    // === HELP ===
    if (lower.includes('help') || lower.includes('what can you do') || lower.includes('commands')) {
      this.showBubble('I can: add task, remind me, add event, log water, log exercise, show tasks, briefing, feed, play, rest! 💬', 6000);
      this.setState('happy');
      setTimeout(() => this.setState(computeState()), 6000);
      return;
    }

    // === DEFAULT: Send to LLM chat ===
    this.showBubble('Thinking... 🤔', 2000);
    try {
      const r = await fetch(this.apiUrl + '/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: msg })
      });
      const data = await r.json();
      this.showBubble(data.response || 'Hmm...', 5000);
      this.setState(data.emotion === 'happy' ? 'happy' : 'idle');
    } catch (err) {
      this.showBubble('Server not connected 📡', 3000);
      this.setState('sad');
    }
    setTimeout(() => this.setState(computeState()), 5000);
  }

  // Save/load position
  savePosition() {
    try {
      const rect = this.container.getBoundingClientRect();
      localStorage.setItem('blankpet_pos', JSON.stringify({ x: rect.left, y: rect.top }));
    } catch (e) {}
  }
  loadPosition() {
    try {
      const pos = JSON.parse(localStorage.getItem('blankpet_pos'));
      if (pos && pos.x !== undefined) {
        this.container.style.position = 'fixed';
        this.container.style.left = pos.x + 'px';
        this.container.style.top = pos.y + 'px';
        this.container.style.transform = 'none';
      }
    } catch (e) {}
  }
}

// === AUTO-START: Initialize the pet when the page loads ===
window.addEventListener('DOMContentLoaded', () => {
  window.blankpet = new BlankPetRenderer();
  console.log('BLANKPET Renderer initialized!');
});
