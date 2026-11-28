"""The processor threads a job may use: only what the container really has, and a suggestion."""
from pathlib import Path

from test_api import client, login  # noqa: F401  (fixtures)

from zilcho_subs import cpu
from zilcho_subs.core import Settings

ROOT = Path(__file__).resolve().parent.parent


def group(tmp_path, text=None):
    if text is not None:
        (tmp_path / 'cpu.max').write_text(text)
    return tmp_path


def test_a_container_limit_is_what_is_possible(tmp_path):
    found = cpu.facts(group(tmp_path, '200000 100000'), affinity=lambda: 8)
    assert found == {'host': 8, 'available': 2, 'limited': True, 'recommended': 2}


def test_without_a_limit_half_is_suggested_to_leave_room(tmp_path):
    found = cpu.facts(group(tmp_path, 'max 100000'), affinity=lambda: 8)
    assert found == {'host': 8, 'available': 8, 'limited': False, 'recommended': 4}
    assert cpu.facts(tmp_path, affinity=lambda: 2)['recommended'] == 2
    assert cpu.facts(tmp_path, affinity=lambda: 1) == {
        'host': 1, 'available': 1, 'limited': False, 'recommended': 1}


def test_the_older_docker_files_part_limits_and_the_top_of_the_range(tmp_path):
    (tmp_path / 'cpu').mkdir()
    (tmp_path / 'cpu' / 'cpu.cfs_quota_us').write_text('150000')
    (tmp_path / 'cpu' / 'cpu.cfs_period_us').write_text('100000')
    assert cpu.facts(tmp_path, affinity=lambda: 8)['available'] == 2
    assert cpu.facts(tmp_path / 'none', affinity=lambda: 128)['available'] == 32


def test_the_page_is_told(client):
    login(client)
    found = client.get('/api/state').json()['cpu']
    assert 1 <= found['recommended'] <= found['available'] <= 32
    assert found['host'] >= found['available']


def test_a_new_install_starts_on_the_suggested_number(monkeypatch):
    monkeypatch.setattr(cpu, 'facts', lambda *a, **k: {'host': 8, 'available': 8,
                                                       'limited': False, 'recommended': 4})
    assert Settings().cpu_threads == 4
    assert Settings(cpu_threads=8).cpu_threads == 8   # the owner's choice is kept


def test_installs_do_not_cap_the_processor():
    for name in ('unraid/zilcho-subs.xml', 'compose.yaml'):
        text = (ROOT / name).read_text(encoding='utf-8')
        assert '--cpus' not in text and 'cpus:' not in text, name
