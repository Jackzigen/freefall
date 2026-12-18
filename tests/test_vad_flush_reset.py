"""flush() reset only _active/_buf, leaving _voiced_samples/_peak_db/_pre from
the flushed utterance behind — the next utterance started early and replayed
the previous one's pre-roll."""

from freefall.audio.vad import EnergyVAD


def pcm(amp: int, n: int) -> bytes:
    return amp.to_bytes(2, "little", signed=True) * n


def test_flush_resets_utterance_state_like_a_natural_end():
    v = EnergyVAD(rate=16000)
    v.feed(pcm(8192, 1440))
    v.flush()

    events = v.feed(pcm(4096, 480))
    assert events == []  # 30 ms of quiet-ish sound must not open a new utterance
    assert v.utterance() == b""


def test_flush_still_emits_the_open_utterance():
    v = EnergyVAD(rate=16000)
    v.feed(pcm(8192, 1440))
    events = v.flush()
    assert len(events) == 1 and events[0].kind == "end" and events[0].pcm


def test_flush_before_any_utterance_does_not_count_toward_the_next_start():
    v = EnergyVAD(rate=16000)
    assert v.feed(pcm(8192, 960)) == []  # 60 ms: below start_ms, still idle
    assert v.flush() == []  # an idle flush resets the partial count too
    assert v.feed(pcm(4096, 480)) == []  # 30 ms alone must stay idle
    assert v.utterance() == b""


def test_flush_drops_pre_flush_audio_from_the_next_utterance():
    v = EnergyVAD(rate=16000)
    v.feed(pcm(8192, 960))  # 60 ms, never opens
    v.flush()
    assert v.feed(pcm(4096, 480)) == []
    opening = v.feed(pcm(8192, 1440))  # 90 ms of post-flush speech opens alone
    assert [e.kind for e in opening] == ["start"]
    assert len(v.utterance()) == (480 + 1440) * 2  # the pre-flush 60 ms is gone
