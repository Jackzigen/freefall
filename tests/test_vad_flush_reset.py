from freefall.audio.vad import EnergyVAD


def test_flush_resets_onset_so_the_next_utterance_needs_its_own_start_ms():
    vad = EnergyVAD(rate=1000, start_ms=20)
    loud = b"\x00\x20" * 10  # 10 samples = 10 ms, well above the speech floor

    vad.feed(loud)
    vad.feed(loud)
    (end,) = vad.flush()
    assert end.kind == "end"

    # The stale voiced count must not carry: one loud chunk is not start_ms yet.
    assert vad.feed(loud) == []


def test_flush_drops_the_preroll_so_the_next_utterance_is_only_its_own_audio():
    vad = EnergyVAD(rate=1000, start_ms=20)
    loud = b"\x00\x20" * 10

    vad.feed(loud)
    vad.feed(loud)
    vad.flush()

    vad.feed(loud)
    (start,) = vad.feed(loud)
    assert start.kind == "start"
    (end,) = vad.flush()
    assert end.pcm == loud * 2
