"""A flushed mid-utterance VAD starts the next utterance from a clean slate."""

from freefall.audio.vad import EnergyVAD

RATE = 16000


def _loud(seconds, amp=8000.0):
    import array
    import math

    n = int(RATE * seconds)
    return array.array("h", (int(amp * math.sin(2 * math.pi * 220 * i / RATE)) for i in range(n))).tobytes()


def silence(seconds):
    return b"\x00\x00" * int(RATE * seconds)


def open_utterance():
    vad = EnergyVAD(rate=RATE)
    (start,) = vad.feed(_loud(0.15))
    assert start.kind == "start"
    return vad


def test_flush_resets_voiced_samples_so_the_next_onset_needs_start_ms_again():
    vad = open_utterance()
    (end,) = vad.flush()
    assert end.kind == "end"

    # The first voiced chunk after the flush must not inherit the closed
    # utterance's voiced count: speech onset needs start_ms again.
    assert vad.feed(_loud(0.05)) == []
    (start,) = vad.feed(_loud(0.05))
    assert start.kind == "start"


def test_flush_resets_peak_db_and_preroll_so_leakage_never_reaches_the_next_utterance():
    vad = open_utterance()
    vad.feed(_loud(0.05))
    (end,) = vad.flush()
    assert end.kind == "end"

    # No stale pre-roll audio from the flushed utterance may open the next one.
    (start,) = vad.feed(_loud(0.15))
    assert start.kind == "start"
    assert end.pcm not in start.pcm
    assert len(start.pcm) <= len(_loud(0.15)) + len(_loud(0.04)) * 12


def test_flush_matches_the_natural_end_reset_exactly():
    vad = open_utterance()
    vad.feed(_loud(0.05))
    events = vad.feed(silence(0.6))
    assert events[-1].kind == "end"
    # The natural end resets the voiced count; the flush must leave the same state.
    assert vad._voiced_samples == 0
    assert vad._peak_db == -120.0
    assert vad._buf == bytearray()
    assert vad._pre == []

    flushed = open_utterance()
    flushed.feed(_loud(0.05))
    (fend,) = flushed.flush()
    assert fend.kind == "end"
    assert flushed._voiced_samples == vad._voiced_samples
    assert flushed._peak_db == vad._peak_db
    assert flushed._buf == vad._buf
    assert flushed._pre == vad._pre
