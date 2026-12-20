from freefall.audio.vad import EnergyVAD


def test_flush_resets_onset_so_the_next_utterance_needs_a_fresh_start():
    vad = EnergyVAD(rate=1000, start_ms=20)
    loud = b"\x01\x20" * 500  # 0.5 s voiced: opens, then the stream stops
    (start,) = vad.feed(loud)
    assert start.kind == "start"
    (end,) = vad.flush()
    assert end.pcm == loud

    # 10 ms of voice is under start_ms: a flushed VAD must not open on it.
    assert vad.feed(loud[:20]) == []
    assert vad.utterance() == b""


def test_flush_drops_pre_roll_so_stale_audio_never_reenters():
    vad = EnergyVAD(rate=1000, start_ms=20)
    loud = b"\x01\x20" * 500
    vad.feed(loud)
    vad.flush()

    (start,) = vad.feed(loud)  # a fresh utterance after the flush
    assert start.kind == "start"
    assert vad.utterance() == loud  # this segment only, nothing from before the flush
