"""Tests for Phase 3: hardware detection, whisper.cpp JSON parsing, and hybrid GPU+CPU speech."""
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

from zilcho_subs import hardware, whisper_gpu
from zilcho_subs.core import Settings
from zilcho_subs.timing import SpeechCheckpoint, recognize_utterances


def test_hardware_modes_and_recommendations(monkeypatch):
    monkeypatch.setattr(hardware, "_cuda_device_name", lambda: "")
    monkeypatch.setattr(hardware, "_vulkan_device_name", lambda: "Intel(R) UHD Graphics 730")
    monkeypatch.setattr(hardware, "_dri_nodes", lambda: ["renderD128"])
    monkeypatch.setattr(hardware.shutil, "which", lambda cmd: "/usr/bin/whisper-cli" if cmd == "whisper-cli" else None)
    info = hardware.detect()
    assert info["gpu_ready"] is True
    assert info["gpu_backend"] == "vulkan"
    assert info["recommended_mode"] == "hybrid"
    by_id = {m["id"]: m for m in info["modes"]}
    assert by_id["hybrid"]["recommended"] is True and by_id["hybrid"]["available"] is True
    assert by_id["parallel"]["available"] is True
    assert by_id["gpu"]["available"] is True
    assert by_id["cpu"]["available"] is True

    # Without GPU, cpu is recommended and GPU modes report unavailable
    monkeypatch.setattr(hardware, "_vulkan_device_name", lambda: "")
    info_cpu = hardware.detect()
    assert info_cpu["gpu_ready"] is False
    assert info_cpu["recommended_mode"] == "cpu"
    assert {m["id"]: m["recommended"] for m in info_cpu["modes"]}["cpu"] is True


def test_whisper_cpp_json_parsing_with_word_timestamps():
    sample = {
        "result": {"language": "en"},
        "transcription": [
            {
                "offsets": {"from": 0, "to": 1500},
                "text": " Hello world.",
                "tokens": [
                    {"text": "[_BEG_]", "offsets": {"from": 0, "to": 0}, "p": 0.99},
                    {"text": " Hello", "offsets": {"from": 100, "to": 600}, "p": 0.95},
                    {"text": " world", "offsets": {"from": 650, "to": 1200}, "p": 0.92},
                    {"text": ".", "offsets": {"from": 1200, "to": 1300}, "p": 0.98},
                ],
            }
        ],
    }
    segs = whisper_gpu._parse_json_output(sample, want_words=True)
    assert len(segs) == 1
    assert segs[0].text == "Hello world."
    assert len(segs[0].words) == 2
    assert segs[0].words[0].word == " Hello"
    assert segs[0].words[1].word == " world."
    assert 0.9 < segs[0].words[0].probability < 0.96


def test_hybrid_gpu_and_cpu_team_up_preserves_order_and_checkpoints(tmp_path):
    audio = np.zeros(16000 * 12, dtype=np.float32)
    intervals = [
        {"start": 0, "end": 16000 * 2},
        {"start": 16000 * 3, "end": 16000 * 5},
        {"start": 16000 * 6, "end": 16000 * 8},
        {"start": 16000 * 9, "end": 16000 * 11},
    ]

    class FakeModel:
        def __init__(self, tag):
            self.tag = tag
            self.calls = 0

        def detect_language(self, audio):
            return ("en", 1.0, [])

        def transcribe(self, chunk, **_kw):
            self.calls += 1
            seg = SimpleNamespace(
                start=0.0,
                end=1.8,
                text=f"Line-{self.tag}-{len(chunk)}",
                words=[SimpleNamespace(start=0.0, end=1.8, word=f"Line-{self.tag}-{len(chunk)}", probability=0.96)],
                no_speech_prob=0.0,
                avg_logprob=-0.05,
                compression_ratio=1.0,
            )
            return [seg], {}

    cpu_m = FakeModel("cpu")
    gpu_m = FakeModel("gpu")
    cp = SpeechCheckpoint(tmp_path / "cp.json", "k1")
    seen_progress = []
    res = recognize_utterances(
        cpu_m,
        audio,
        Settings(source_language="en", processing_mode="hybrid"),
        "transcribe",
        lambda t: seen_progress.append(t),
        lambda _a, **_kw: intervals,
        checkpoint=cp,
        gpu_model=gpu_m,
    )
    assert len(res["segments"]) == 4
    # Timestamps must be strictly monotonic in original order!
    starts = [s["start"] for s in res["segments"]]
    assert starts == sorted(starts)
    assert seen_progress == sorted(seen_progress)
    assert cpu_m.calls + gpu_m.calls == 4
    assert cp.load()["completed"] == 4


def test_hybrid_falls_back_cleanly_if_gpu_fails(tmp_path):
    audio = np.zeros(16000 * 8, dtype=np.float32)
    intervals = [{"start": 0, "end": 16000 * 2}, {"start": 16000 * 3, "end": 16000 * 5}]

    class FailingGpu:
        def detect_language(self, audio):
            raise whisper_gpu.GpuUnavailableError("Vulkan failed")

        def transcribe(self, chunk, **_kw):
            raise whisper_gpu.GpuUnavailableError("Vulkan failed")

    class WorkingCpu:
        def detect_language(self, audio):
            return ("en", 1.0, [])

        def transcribe(self, chunk, **_kw):
            seg = SimpleNamespace(
                start=0.0, end=1.5, text="Recovered",
                words=[SimpleNamespace(start=0.0, end=1.5, word="Recovered", probability=0.95)],
                no_speech_prob=0.0, avg_logprob=-0.05, compression_ratio=1.0,
            )
            return [seg], {}

    res = recognize_utterances(
        WorkingCpu(),
        audio,
        Settings(source_language="auto", processing_mode="hybrid"),
        "transcribe",
        lambda _t: None,
        lambda _a, **_kw: intervals,
        gpu_model=FailingGpu(),
    )
    assert len(res["segments"]) == 2
    assert all(s["text"] == "Recovered" for s in res["segments"])
