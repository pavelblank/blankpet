"""
BLANKPET — Voice presets
========================
Single source of truth for the pet's speaking voices, shared by pet.py (which
plays them) and main.py (which serves the admin dropdown + preview button).

Two engines, deliberately:
  - "gtts"  — Google Translate's free TTS endpoint. Natural sounding, but it
              only ever returns one voice, so gender/age are faked by shifting
              pitch and tempo afterwards. Needs network + ffmpeg.
  - "sapi"  — Windows' built-in speech (David = male, Zira = female) via COM.
              Robotic, but it is a genuinely male voice and works offline.
              gTTS pitched down never sounds properly male, which is the whole
              reason this second engine exists.

Both paths return plain WAV bytes so callers don't care which one ran.
"""
import io
import os
import subprocess
import tempfile

# pitch  = playback-rate multiplier applied after synthesis (1.0 = unchanged)
# speed  = desired OVERALL pace vs. normal speech (0.85 = 15% slower)
# The ffmpeg atempo filter is solved backwards from those two: raising pitch by
# resampling also speeds the clip up, so atempo has to undo exactly that much.
VOICE_PRESETS = {
    "cute": {
        "label": "Cute (default)", "engine": "gtts",
        "tld": "co.uk", "pitch": 1.40, "speed": 0.85,
    },
    "baby": {
        "label": "Baby", "engine": "gtts",
        "tld": "co.uk", "pitch": 1.75, "speed": 0.86,
    },
    "woman": {
        "label": "Woman", "engine": "gtts",
        "tld": "com", "pitch": 1.05, "speed": 0.95,
    },
    "sweet": {
        "label": "Sweet & slow", "engine": "gtts",
        "tld": "co.uk", "pitch": 1.25, "speed": 0.78,
    },
    "man": {
        "label": "Man", "engine": "sapi",
        "sapi_match": "david", "sapi_rate": 0, "sapi_pitch": -2,
    },
    "deep": {
        "label": "Deep / raspy", "engine": "gtts",
        "tld": "co.uk", "pitch": 0.80, "speed": 0.85,
    },
}

DEFAULT_PRESET = "cute"

PREVIEW_TEXT = "Hi! This is how I sound. Do you like my voice?"

# ── Sound effects ───────────────────────────────────────────────────────────
# Shared by pet.py (plays the file) and main.py (serves the same file to the
# admin page's test button). It lives here because the two used to keep private
# copies: the pet played these mp3s while admin's test button synthesized
# winsound beeps, so "purr" in admin sounded nothing like "purr" from the pet.
SOUND_EFFECTS = {
    "click": "tap.mp3",
    "purr": "purr.mp3",
    "bark": "peek.mp3",
    "chirp": "peek.mp3",
    "crunch": "tap.mp3",
    "snore": "sigh.mp3",
    "happy": "yay.mp3",
    "sad": "oof.mp3",
    "wait": "wait.mp3",
    # The clips that ship in assets/sounds, addressable by their own names —
    # the pet was already calling play_sound("yay"/"tap"/"surprised") and
    # silently getting the click sound because they weren't listed here.
    "tap": "tap.mp3",
    "yay": "yay.mp3",
    "oof": "oof.mp3",
    "sigh": "sigh.mp3",
    "hmm": "hmm.mp3",
    "peek": "peek.mp3",
    "wheee": "wheee.mp3",
    "surprised": "surprised.mp3",
    # Emotional gestures. These point at dedicated files that do NOT ship yet;
    # SOUND_FALLBACKS below stands in until someone drops the real clip into
    # assets/sounds, at which point it is picked up with no code change.
    "cry": "cry.mp3",
    "smile": "smile.mp3",
    "angry": "angry.mp3",
    "grumpy": "grumpy.mp3",
    "whine": "whine.mp3",
}

# Nearest existing clip for a name whose own file isn't present yet.
SOUND_FALLBACKS = {
    "cry": "sigh.mp3",
    "smile": "yay.mp3",
    "angry": "oof.mp3",
    "grumpy": "hmm.mp3",
    "whine": "hmm.mp3",
}

SOUNDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds")


def sound_path(sound_type, fallback=False):
    """Absolute path of the mp3 for `sound_type`, or None if unknown/missing.

    `fallback=True` substitutes the click sound for an unknown name — right for
    the pet, which should never go silent mid-animation over a typo. The admin
    test button leaves it off, so a name that doesn't exist surfaces as a 404
    instead of quietly playing something else and looking like it worked.
    """
    filename = SOUND_EFFECTS.get(sound_type)
    if filename is None:
        if not fallback:
            return None
        filename = SOUND_EFFECTS["click"]
    path = os.path.join(SOUNDS_DIR, filename)
    if os.path.exists(path):
        return path
    # The mapped clip isn't on disk. For the emotional names that ship without
    # audio, stand in with the nearest one rather than going silent; drop the
    # real file in later and this branch stops being taken.
    substitute = SOUND_FALLBACKS.get(sound_type)
    if substitute:
        alt = os.path.join(SOUNDS_DIR, substitute)
        if os.path.exists(alt):
            return alt
    return None


def list_sounds():
    return [{"key": k, "file": v} for k, v in SOUND_EFFECTS.items()]


def get_preset(name):
    """Never raises — an unknown/stale preset name falls back to the default."""
    return VOICE_PRESETS.get(name or "", VOICE_PRESETS[DEFAULT_PRESET])


def list_presets():
    """Shape the admin dropdown consumes."""
    return [{"key": k, "label": v["label"], "engine": v["engine"]}
            for k, v in VOICE_PRESETS.items()]


def _atempo_chain(factor):
    """ffmpeg's atempo only accepts 0.5–100 per instance, and the baby preset
    lands below that. Chain filters so the product still equals `factor`."""
    parts = []
    remaining = factor
    while remaining < 0.5:
        parts.append("atempo=0.5")
        remaining /= 0.5
    parts.append(f"atempo={remaining:.4f}")
    return ",".join(parts)


def _synthesize_gtts(text, preset):
    from gtts import gTTS
    from pydub import AudioSegment

    mp3_buf = io.BytesIO()
    gTTS(text=text, lang="en", tld=preset.get("tld", "co.uk")).write_to_fp(mp3_buf)

    # Step 1: correct the pace (pitch-preserving), so step 2's resampling lands
    # on the intended overall speed.
    atempo = preset["speed"] / preset["pitch"]
    proc = subprocess.run(
        ["ffmpeg", "-i", "pipe:0", "-filter:a", _atempo_chain(atempo), "-f", "wav", "pipe:1"],
        input=mp3_buf.getvalue(), capture_output=True, timeout=20,
    )
    if proc.returncode != 0 or not proc.stdout:
        return None
    slowed = AudioSegment.from_file(io.BytesIO(proc.stdout), format="wav")

    # Step 2: shift pitch by reinterpreting the sample rate, then restore the
    # real rate so playback speed is unchanged and only timbre moved.
    shifted = slowed._spawn(slowed.raw_data, overrides={
        "frame_rate": int(slowed.frame_rate * preset["pitch"])
    }).set_frame_rate(slowed.frame_rate)

    out = io.BytesIO()
    shifted.export(out, format="wav")
    return out.getvalue()


def _synthesize_sapi(text, preset):
    """Windows SAPI → WAV bytes. Always called from a worker thread, so COM has
    to be initialised on that thread explicitly."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    tmp_path = None
    try:
        voice = win32com.client.Dispatch("SAPI.SpVoice")

        wanted = preset.get("sapi_match", "").lower()
        if wanted:
            for v in voice.GetVoices():
                if wanted in v.GetDescription().lower():
                    voice.Voice = v
                    break

        voice.Rate = int(preset.get("sapi_rate", 0))

        fd, tmp_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)

        stream = win32com.client.Dispatch("SAPI.SpFileStream")
        stream.Open(tmp_path, 3)  # 3 = SSFMCreateForWrite
        voice.AudioOutputStream = stream
        # SAPI takes pitch as inline markup, not as a property.
        voice.Speak(f'<pitch absmiddle="{int(preset.get("sapi_pitch", 0))}"/>{text}')
        stream.Close()
        voice.AudioOutputStream = None

        with open(tmp_path, "rb") as f:
            return f.read()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        pythoncom.CoUninitialize()


def synthesize(text, preset_name=DEFAULT_PRESET):
    """Render `text` in the named voice and return WAV bytes (None on failure).

    Blocking — network for gTTS, COM + disk for SAPI. Call it off the main
    thread; the Tkinter UI freezes for the duration otherwise.
    """
    text = (text or "").strip()
    if not text:
        return None
    preset = get_preset(preset_name)
    try:
        if preset["engine"] == "sapi":
            return _synthesize_sapi(text, preset)
        return _synthesize_gtts(text, preset)
    except Exception as e:
        print(f"[voice] synthesis failed ({preset_name}): {e}")
        return None
