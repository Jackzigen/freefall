import asyncio
import io
import wave
from types import SimpleNamespace

from freefall.audio import sources
from freefall.audio.sources import wav_chunks


def _wav_bytes(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def _fake_clock(monkeypatch):
    """Replace asyncio with a clock that only moves when the test advances it."""
    state = {"now": 0.0}

    async def sleep(delay):
        state["now"] += delay

    monkeypatch.setattr(
        sources,
        "asyncio",
        SimpleNamespace(get_running_loop=lambda: SimpleNamespace(time=lambda: state["now"]), sleep=sleep),
    )
    return state


def test_realtime_pacing_holds_the_audio_clock(tmp_path, monkeypatch):
    state = _fake_clock(monkeypatch)
    rate = 8000
    path = tmp_path / "tone.wav"
    path.write_bytes(_wav_bytes(b"\x00\x20" * (rate * 30 // 1000 * 4), rate))

    async def run():
        times = []
        async for _, _rate in wav_chunks(path, realtime=True, chunk_ms=30):
            times.append(round(state["now"] * 1000))
            # 45 ms of work inside the first slot, 5 ms after that: a slow
            # consumer must not drag the stream off the 30 ms grid, and the
            # slot it missed is skipped instead of replayed.
            state["now"] += 0.045 if len(times) == 1 else 0.005
        return times

    assert asyncio.run(run()) == [30, 75, 90, 120]


def test_realtime_pacing_skips_a_late_slot(tmp_path, monkeypatch):
    state = _fake_clock(monkeypatch)
    rate = 8000
    path = tmp_path / "tone.wav"
    path.write_bytes(_wav_bytes(b"\x00\x20" * (rate * 30 // 1000 * 3), rate))

    async def run():
        times = []
        async for _, _rate in wav_chunks(path, realtime=True, chunk_ms=30):
            times.append(round(state["now"] * 1000))
            state["now"] += 0.035  # 5 ms past every slot: delivery stays on schedule
        return times

    assert asyncio.run(run()) == [30, 65, 100]
