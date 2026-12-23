"""A flushed VAD is fresh: the next request gets no state left over from the
last one — no early open from carried voiced samples, no noise escape keyed on
the old utterance's peak, and no stale pre-roll from before the flush."""

import array
import math

from freefall.audio.vad import EnergyVAD

RATE = 16000


def tone(seconds, amp=8000.0, freq=220):
    n = int(RATE * seconds)
    return array.array("h", (int(amp * math.sin(2 * math.pi * freq * i / RATE)) for i in range(n))).tobytes()


def test_flush_resets_voiced_samples_so_the_next_request_counts_from_zero():
    vad = EnergyVAD(rate=RATE, start_ms=90)
    vad.feed(tone(89 / 1000))  # one sample short of opening
    assert vad.flush() == []
    # The carried samples must not count toward the next utterance's onset.
    assert vad.feed(tone(1 / 1000)) == []


def test_flush_resets_peak_db_so_noise_escape_needs_its_own_loud_part():
    vad = EnergyVAD(rate=RATE)
    vad.feed(tone(0.15))
    (end,) = vad.flush()
    assert end.kind == "end"
    # A steady fan right after the flush: with the old peak carried over, the
    # fan sits far enough under it to count as noise escape and the false
    # utterance closes; fresh, the fan is its own loudest part and the escape
    # never fires.
    fan = array.array("h", (300 for _ in range(2 * RATE * 3))).tobytes()
    assert "end" not in [e.kind for e in vad.feed(fan)]


def test_flush_drops_preroll_so_no_audio_from_before_it_leaks_in():
    vad = EnergyVAD(rate=RATE, start_ms=90)
    vad.feed(tone(0.05))
    vad.feed(bytes(2 * RATE))  # a second of silence
    assert vad.flush() == []
    # The next request must behave exactly like a fresh VAD fed the same audio.
    fresh = EnergyVAD(rate=RATE, start_ms=90)
    assert vad.feed(tone(0.02)) == fresh.feed(tone(0.02)) == []
    assert [(e.kind, e.pcm) for e in vad.feed(tone(0.07))] == [(e.kind, e.pcm) for e in fresh.feed(tone(0.07))]
    (utter,) = vad.feed(tone(0.07))
    assert utter.kind == "speech"
    (end,) = vad.flush()
    # The utterance is exactly the audio fed after the flush: nothing from
    # before it leaks into the front.
    assert end.pcm == tone(0.02) + tone(0.07) + tone(0.07)
