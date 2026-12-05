"""ONNX Runtime reports to Microsoft unless switched off before it loads."""
import os
from pathlib import Path

from zilcho_subs.pipeline import local_environment


def test_image_switches_onnxruntime_telemetry_off_for_every_process():
    dockerfile = (Path(__file__).parent.parent / 'Dockerfile').read_text(encoding='utf-8')
    runtime = dockerfile.split(' AS runtime', 1)[1]
    assert 'ORT_DISABLE_TELEMETRY=1' in next(l for l in runtime.splitlines() if l.startswith('ENV '))


def test_jobs_switch_it_off_even_outside_the_image(tmp_path, monkeypatch):
    monkeypatch.setattr(os, 'environ', {'ORT_DISABLE_TELEMETRY': '0'})
    local_environment(tmp_path)
    assert os.environ['ORT_DISABLE_TELEMETRY'] == '1'
