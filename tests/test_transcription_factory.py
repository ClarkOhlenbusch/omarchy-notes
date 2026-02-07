"""Tests for transcription engine selection compatibility."""

from omarchy_notes import transcription as t


def test_normalize_engine_name_aliases():
    assert t.normalize_engine_name(None) == "moonshine"
    assert t.normalize_engine_name("moonshine") == "moonshine"
    assert t.normalize_engine_name("faster_whisper") == "faster_whisper"
    assert t.normalize_engine_name("faster-whisper") == "faster_whisper"
    assert t.normalize_engine_name("whisper") == "faster_whisper"


def test_create_transcription_engine_selects_moonshine(monkeypatch):
    calls = {}

    class FakeMoonshine:
        def __init__(self, **kwargs):
            calls["moonshine"] = kwargs

    class FakeWhisper:
        def __init__(self, **kwargs):
            calls["whisper"] = kwargs

    monkeypatch.setattr(t, "MoonshineTranscriptionEngine", FakeMoonshine)
    monkeypatch.setattr(t, "FasterWhisperEngine", FakeWhisper)

    engine, name = t.create_transcription_engine(
        engine="moonshine",
        moonshine_model="UsefulSensors/moonshine-tiny",
        model_size="small.en",
        device="cpu",
        compute_type="int8",
        vad_enabled=False,
        vad_threshold=0.5,
        sample_rate=48000,
        max_pending_tasks=3,
        max_workers=2,
    )

    assert name == "moonshine"
    assert isinstance(engine, FakeMoonshine)
    assert "moonshine" in calls
    assert calls["moonshine"]["model_id"] == "UsefulSensors/moonshine-tiny"
    assert "whisper" not in calls


def test_create_transcription_engine_selects_faster_whisper(monkeypatch):
    calls = {}

    class FakeMoonshine:
        def __init__(self, **kwargs):
            calls["moonshine"] = kwargs

    class FakeWhisper:
        def __init__(self, **kwargs):
            calls["whisper"] = kwargs

    monkeypatch.setattr(t, "MoonshineTranscriptionEngine", FakeMoonshine)
    monkeypatch.setattr(t, "FasterWhisperEngine", FakeWhisper)

    engine, name = t.create_transcription_engine(
        engine="faster-whisper",
        moonshine_model="UsefulSensors/moonshine-tiny",
        model_size="small.en",
        device="cpu",
        compute_type="int8",
        vad_enabled=True,
        vad_threshold=0.5,
        sample_rate=48000,
        max_pending_tasks=3,
        max_workers=2,
    )

    assert name == "faster_whisper"
    assert isinstance(engine, FakeWhisper)
    assert "whisper" in calls
    assert calls["whisper"]["model_size"] == "small.en"
    assert calls["whisper"]["sample_rate"] == 48000
    assert "moonshine" not in calls


def test_moonshine_accepts_input_values(monkeypatch):
    """Moonshine transcribe path must support processor output with input_values key."""
    import numpy as np
    import torch

    class FakeInputs(dict):
        def to(self, device):
            for k, v in self.items():
                self[k] = v.to(device)
            return self

    class FakeProcessor:
        def __call__(self, audio_data, return_tensors, sampling_rate):
            assert return_tensors == "pt"
            return FakeInputs(
                input_values=torch.tensor(audio_data, dtype=torch.float32).unsqueeze(0),
                attention_mask=torch.ones((1, len(audio_data)), dtype=torch.long),
            )

        def batch_decode(self, generated_ids, skip_special_tokens=True):
            return ["hello world"]

    class FakeModel:
        def to(self, device):
            return self

        def eval(self):
            return self

        def generate(self, **kwargs):
            assert "input_values" in kwargs
            return torch.tensor([[1, 2, 3]])

    from omarchy_notes.transcription import moonshine_engine as me

    monkeypatch.setattr(me, "MOONSHINE_AVAILABLE", True)
    monkeypatch.setattr(me, "AutoProcessor", type("AP", (), {"from_pretrained": staticmethod(lambda _m: FakeProcessor())}))
    monkeypatch.setattr(me, "MoonshineForConditionalGeneration", type("MM", (), {"from_pretrained": staticmethod(lambda _m: FakeModel())}))

    engine = me.MoonshineTranscriptionEngine(model_id="fake/model", device="cpu")
    try:
        audio = np.zeros(16000, dtype=np.float32)
        segments = engine.transcribe_audio(audio, source_sample_rate=16000)
        assert len(segments) == 1
        assert segments[0]["text"] == "hello world"
    finally:
        engine.close()
