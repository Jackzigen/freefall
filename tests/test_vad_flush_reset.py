"""flush() hands the same reset the natural end gives the next request."""

from freefall.audio.vad import EnergyVAD


def tone(seconds, rate=16000, amp=8000.0, freq=220):
    import array
    import math

    n = int(rate * seconds)
    return array.array("h", (int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(n))).tobytes()


def test_flush_resets_speech_onset_like_a_natural_end():
    vad = EnergyVAD(rate=1000, start_ms=20)
    pcm = tone(0.01, rate=1000)

    vad.feed(pcm)
    vad.feed(pcm)
    (end,) = vad.flush()
    assert end.kind == "end"

    # Without the reset the leftover onset count opens the next request instantly.
    assert vad.feed(pcm) == []
    (start,) = vad.feed(pcm)
    assert start.kind == "start"


def test_flush_clears_pre_roll_so_it_cannot_leak_into_the_next_request():
    vad = EnergyVAD(rate=1000, start_ms=20)
    pcm = tone(0.01, rate=1000)

    vad.feed(pcm)
    vad.feed(pcm)
    (end,) = vad.flush()
    assert end.kind == "end"

    # The next request keeps only its own pre-roll, not chunks from the flushed one.
    assert vad.feed(pcm) == []
    out = vad.feed(pcm)
    assert [event.kind for event in out] == ["start"]
    (end2,) = vad.flush()
    assert end2.pcm == pcm * 2
