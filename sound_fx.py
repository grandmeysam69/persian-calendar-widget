"""Lightweight synthesized pleasant chimes for reminder pre-alerts and due notifications.

Generates clean 16-bit PCM WAV waveforms in memory (zero external audio files or QtMultimedia deps)
and plays them asynchronously via Windows winsound.
"""
from __future__ import annotations

import io
import math
import os
import struct
import threading
import wave

SAMPLE_RATE = 44100


def _synth_chime_wav(notes: tuple[tuple[float, float, float, float], ...], tail_pad: float = 0.14) -> bytes:
    """Synthesize warm marimba/glockenspiel harmonic notes into in-memory WAV bytes.

    Each tuple in *notes*: ``(start_sec, freq_hz, dur_sec, amp)``.
    """
    total_sec = max((st + dur for st, _f, dur, _a in notes), default=0.3) + tail_pad
    n_samples = max(1, int(total_sec * SAMPLE_RATE))
    buf = [0.0] * n_samples

    for start_sec, freq_hz, dur_sec, amp in notes:
        s0 = max(0, int(start_sec * SAMPLE_RATE))
        n_note = int((dur_sec + 0.10) * SAMPLE_RATE)
        attack = max(1, int(0.012 * SAMPLE_RATE))
        for i in range(n_note):
            idx = s0 + i
            if idx >= n_samples:
                break
            t = i / SAMPLE_RATE
            env = (i / attack) if i < attack else math.exp(-t * (5.8 / max(0.12, dur_sec)))
            # Warm fundamental + soft octave shimmer + faint 3rd harmonic bell color
            val = (
                math.sin(2.0 * math.pi * freq_hz * t) * 0.72
                + math.sin(2.0 * math.pi * (freq_hz * 2.0) * t) * 0.21 * math.exp(-t * 8.0)
                + math.sin(2.0 * math.pi * (freq_hz * 3.0) * t) * 0.07 * math.exp(-t * 14.0)
            )
            buf[idx] += amp * env * val

    # Soft limiter & 16-bit PCM pack
    pcm = bytearray(n_samples * 2)
    for idx, sample in enumerate(buf):
        clamped = max(-0.96, min(0.96, sample))
        struct.pack_into("<h", pcm, idx * 2, int(clamped * 32767))

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(pcm))
    return out.getvalue()


_PRE_ALERT_WAV: bytes | None = None
_DUE_REMINDER_WAV: bytes | None = None
_AZAN_CHIME_WAV: bytes | None = None


def pre_alert_wav() -> bytes:
    """Gentle, cute two-note ascending bubble/marimba chime for advance alert notifications."""
    global _PRE_ALERT_WAV
    if _PRE_ALERT_WAV is None:
        # Soft E6 -> B6 warm chime (~0.48s)
        _PRE_ALERT_WAV = _synth_chime_wav((
            (0.00, 1318.51, 0.22, 0.42),
            (0.11, 1975.53, 0.32, 0.46),
        ))
    return _PRE_ALERT_WAV


def due_reminder_wav() -> bytes:
    """Cheerful, crisp four-note sparkle chime when the actual reminder moment arrives."""
    global _DUE_REMINDER_WAV
    if _DUE_REMINDER_WAV is None:
        # Bright C6 -> E6 -> G6 -> C7 playful sparkle (~0.72s)
        _DUE_REMINDER_WAV = _synth_chime_wav((
            (0.00, 1046.50, 0.20, 0.36),
            (0.08, 1318.51, 0.22, 0.40),
            (0.16, 1567.98, 0.26, 0.42),
            (0.25, 2093.00, 0.42, 0.48),
        ))
    return _DUE_REMINDER_WAV


def azan_chime_wav() -> bytes:
    """Serene, warm meditative sanctuary chord for daily prayer / Azan notifications."""
    global _AZAN_CHIME_WAV
    if _AZAN_CHIME_WAV is None:
        # Warm fifths + octave D5 -> A5 -> D6 -> F#6 (~1.15s)
        _AZAN_CHIME_WAV = _synth_chime_wav((
            (0.00, 587.33, 0.42, 0.38),
            (0.18, 880.00, 0.46, 0.42),
            (0.36, 1174.66, 0.55, 0.44),
            (0.56, 1479.98, 0.65, 0.40),
        ), tail_pad=0.22)
    return _AZAN_CHIME_WAV


def _play_wav_bytes(data: bytes) -> None:
    if os.getenv("QT_QPA_PLATFORM") == "offscreen":
        return

    def _run() -> None:
        try:
            import winsound

            winsound.PlaySound(data, winsound.SND_MEMORY)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def play_pre_alert_sound() -> None:
    """Play cute advance-warning notification chime."""
    _play_wav_bytes(pre_alert_wav())


def play_due_reminder_sound() -> None:
    """Play playful reminder-arrival chime."""
    _play_wav_bytes(due_reminder_wav())


def play_azan_chime_sound() -> None:
    """Play serene meditative chime for daily Azan / prayer time reminders."""
    _play_wav_bytes(azan_chime_wav())
