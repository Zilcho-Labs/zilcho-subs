"""Optional Vulkan GPU Whisper speech engine powered by whisper.cpp (MIT).

Exposes the same detect_language / transcribe interface as faster_whisper.WhisperModel
so Zilcho Subs keeps identical word-level timing, pause/resume checkpoints, confidence
scoring, hallucination filtering, and song lyrics alignment across both CPU and GPU.
"""
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import wave

import numpy as np

from .core import MODELS

SAMPLE_RATE = 16000
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

GGML_REPO = "ggerganov/whisper.cpp"
GGML_FILES = {
    "tiny": "ggml-tiny.bin",
    "base": "ggml-base.bin",
    "small": "ggml-small.bin",
    "medium": "ggml-medium.bin",
    "large-v3": "ggml-large-v3.bin",
}
_DTW_PRESETS = {
    "tiny": "tiny",
    "base": "base",
    "small": "small",
    "medium": "medium",
    "large-v3": "large.v3",
}


class GpuUnavailableError(RuntimeError):
    """Raised when the GPU backend cannot execute so the pipeline can fall back to CPU."""


@dataclass
class _Word:
    start: float
    end: float
    word: str
    probability: float | None = None


@dataclass
class _Segment:
    start: float
    end: float
    text: str
    words: list[_Word] = field(default_factory=list)
    avg_logprob: float = -0.2
    no_speech_prob: float = 0.0
    compression_ratio: float = 1.0


def ggml_dir(config: Path) -> Path:
    return Path(config) / "models-ggml"


def ggml_path(config: Path, name: str) -> Path:
    if name not in GGML_FILES:
        raise ValueError("Invalid speech model")
    return ggml_dir(config) / GGML_FILES[name]


def ggml_ready(config: Path, name: str) -> bool:
    if name not in MODELS:
        return False
    p = ggml_path(config, name)
    return p.is_file() and p.stat().st_size > 1_000_000


def download_ggml_model(config: Path, name: str, work: Path) -> Path:
    """Download the matching official GGML Whisper weight file for Vulkan GPU use."""
    if name not in GGML_FILES:
        raise ValueError("Invalid speech model")
    dest = ggml_path(config, name)
    if ggml_ready(config, name):
        return dest
    from huggingface_hub import hf_hub_download
    ggml_dir(config).mkdir(parents=True, exist_ok=True)
    staged = Path(work) / ("ggml-" + name)
    staged.mkdir(parents=True, exist_ok=True)
    downloaded = Path(hf_hub_download(GGML_REPO, GGML_FILES[name], local_dir=str(staged)))
    if not downloaded.is_file() or downloaded.stat().st_size < 1_000_000:
        raise ValueError("Incomplete GPU speech model download")
    shutil.move(str(downloaded), str(dest))
    (ggml_dir(config) / f"{name}.ready.json").write_text(
        json.dumps({"model": name, "file": GGML_FILES[name], "installed": time.time()}),
        encoding="utf-8",
    )
    return dest


def remove_ggml_model(config: Path, name: str) -> None:
    if name not in GGML_FILES:
        return
    for p in (ggml_path(config, name), ggml_dir(config) / f"{name}.ready.json"):
        if p.is_file() and not p.is_symlink():
            p.unlink()


def _write_wav(audio: np.ndarray, path: Path) -> None:
    arr = np.asarray(audio, dtype=np.float32)
    clipped = np.clip(arr, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _parse_json_output(data: dict, want_words: bool) -> list[_Segment]:
    """Convert whisper-cli -ojf JSON output into faster-whisper-compatible segments."""
    segments: list[_Segment] = []
    for item in data.get("transcription", []) or []:
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        offsets = item.get("offsets") or {}
        seg_start = float(offsets.get("from", 0)) / 1000.0
        seg_end = float(offsets.get("to", 0)) / 1000.0
        if seg_end <= seg_start:
            seg_end = seg_start + 0.05
        tokens = item.get("tokens") or []
        words: list[_Word] = []
        probs: list[float] = []
        if want_words and tokens:
            cur_text = ""
            cur_start = None
            cur_end = None
            cur_probs: list[float] = []

            def flush_word():
                nonlocal cur_text, cur_start, cur_end, cur_probs
                if cur_text.strip() and cur_start is not None and cur_end is not None:
                    a = max(0.0, cur_start)
                    b = max(a + 0.01, cur_end)
                    prob = sum(cur_probs) / len(cur_probs) if cur_probs else None
                    words.append(_Word(start=a, end=b, word=cur_text, probability=prob))
                cur_text, cur_start, cur_end, cur_probs = "", None, None, []

            for tok in tokens:
                raw = str(tok.get("text") or "")
                # Skip special whisper tokens such as [_BEG_], [_TT_100], etc.
                if raw.startswith("[_") and raw.endswith("]"):
                    continue
                t_off = tok.get("offsets") or {}
                t_dtw = tok.get("t_dtw")
                t0 = float(t_off.get("from", seg_start * 1000)) / 1000.0
                t1 = float(t_off.get("to", seg_end * 1000)) / 1000.0
                if isinstance(t_dtw, (int, float)) and t_dtw >= 0:
                    # whisper.cpp t_dtw is in centiseconds (10ms)
                    center = float(t_dtw) / 100.0
                    if t1 <= t0:
                        t0, t1 = max(0.0, center - 0.05), center + 0.05
                p = tok.get("p")
                if isinstance(p, (int, float)) and math.isfinite(p):
                    probs.append(float(p))
                if raw.startswith(" ") and cur_text:
                    flush_word()
                cur_text += raw
                cur_start = t0 if cur_start is None else min(cur_start, t0)
                cur_end = t1 if cur_end is None else max(cur_end, t1)
                if isinstance(p, (int, float)) and math.isfinite(p):
                    cur_probs.append(float(p))
            flush_word()
        avg_prob = sum(probs) / len(probs) if probs else 0.9
        avg_logprob = math.log(max(1e-6, min(1.0, avg_prob)))
        segments.append(_Segment(
            start=seg_start,
            end=seg_end,
            text=text,
            words=words,
            avg_logprob=avg_logprob,
            no_speech_prob=0.0,
            compression_ratio=1.0,
        ))
    return segments


class WhisperCppModel:
    """Runs whisper-cli with Vulkan GPU acceleration on 16kHz float32 audio chunks."""

    def __init__(self, model_file: Path, model_name: str = "medium", threads: int = 2, use_gpu: bool = True):
        self.model_file = Path(model_file)
        self.model_name = model_name
        self.threads = max(1, int(threads))
        self.use_gpu = bool(use_gpu)
        self.binary = shutil.which("whisper-cli")
        if not self.binary:
            raise GpuUnavailableError("whisper-cli is not installed")
        if not self.model_file.is_file():
            raise GpuUnavailableError(f"GPU speech model file missing: {self.model_file.name}")

    def _run_cli(self, wav_path: Path, extra_args: list[str], out_prefix: Path | None = None) -> subprocess.CompletedProcess:
        cmd = [self.binary, "-m", str(self.model_file), "-f", str(wav_path), "-t", str(self.threads), "-np"]
        if not self.use_gpu:
            cmd.append("--no-gpu")
        if out_prefix is not None:
            cmd.extend(["-ojf", "-of", str(out_prefix)])
        cmd.extend(extra_args)
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=_NO_WINDOW)
        except (OSError, subprocess.SubprocessError) as exc:
            raise GpuUnavailableError(f"whisper-cli failed to run: {exc}") from exc
        if res.returncode != 0:
            err = (res.stderr or res.stdout or "").strip()[-300:]
            raise GpuUnavailableError(f"whisper-cli exited with {res.returncode}: {err}")
        return res

    def detect_language(self, audio: np.ndarray):
        with tempfile.TemporaryDirectory(prefix="wcpp-lang-") as tmp:
            wav = Path(tmp) / "clip.wav"
            out_prefix = Path(tmp) / "out"
            _write_wav(audio, wav)
            self._run_cli(wav, ["-dl", "-l", "auto"], out_prefix=out_prefix)
            jpath = Path(str(out_prefix) + ".json")
            if jpath.is_file():
                data = json.loads(jpath.read_text(encoding="utf-8", errors="replace"))
                lang = ((data.get("result") or {}).get("language") or "en").strip().lower()
                return (lang or "en", 1.0, [])
        return ("en", 1.0, [])

    def transcribe(self, audio: np.ndarray, language: str = "en", task: str = "transcribe",
                   word_timestamps: bool = False, vad_filter: bool = False,
                   condition_on_previous_text: bool = False, beam_size: int = 5, **_kwargs):
        with tempfile.TemporaryDirectory(prefix="wcpp-run-") as tmp:
            wav = Path(tmp) / "chunk.wav"
            out_prefix = Path(tmp) / "out"
            _write_wav(audio, wav)
            args = ["-l", language or "auto", "-bs", str(max(1, int(beam_size)))]
            if task == "translate":
                args.append("-tr")
            if word_timestamps:
                args.extend(["-ml", "1", "-sow"])
                preset = _DTW_PRESETS.get(self.model_name)
                if preset:
                    args.extend(["-dtw", preset])
            if not condition_on_previous_text:
                args.append("-mc")
                args.append("0")
            self._run_cli(wav, args, out_prefix=out_prefix)
            jpath = Path(str(out_prefix) + ".json")
            if not jpath.is_file():
                return [], {"language": language}
            data = json.loads(jpath.read_text(encoding="utf-8", errors="replace"))
            segments = _parse_json_output(data, want_words=word_timestamps)
            return segments, {"language": (data.get("result") or {}).get("language") or language}
