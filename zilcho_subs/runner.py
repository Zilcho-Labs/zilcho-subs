import logging
import shutil
import os
import signal
import subprocess
import sys
import threading
import time
from .core import allowed_hour
from .monitor import scan_once  # noqa: F401  (old import path)

log = logging.getLogger(__name__)


class Runner:
    def __init__(self, store, media_root, notifier=None):
        self.store = store
        self.root = media_root
        self.notifier = notifier
        self.stop_event = threading.Event()
        self.thread = None
        self.process = None
        self._slots = {}  # slot name -> (job_id, Popen, log_handle)
        self.last_scan = 0

    def start(self):
        self.store.recover()
        self.thread = threading.Thread(target=self.loop, name="zilcho-queue", daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=8)

    def terminate(self, p):
        if p.poll() is not None:
            return
        if os.name == 'nt':
            p.terminate()
        else:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                return
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                p.kill()
            else:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            p.wait(timeout=3)

    def _notify_outcome(self, job):
        if self.notifier is None or job['kind'] not in ('subtitle', 'lyrics', 'text'):
            return
        name = job['spec'].get('name') or job['spec'].get('path') or job['kind']
        status = job['status']
        if status == 'completed':
            what = 'Lyrics' if job['kind'] == 'lyrics' else 'Subtitles'
            self.notifier.publish('ready', f'Zilcho Subs: {what} ready', f'{what} finished for {name}.')
            if job['kind'] == 'subtitle':
                rows = self.store.quality([job['id']]).get(job['id'], {})
                confs = [r['confidence'] for r in rows.values() if r.get('confidence') is not None]
                if confs and min(confs) < 0.85:
                    pct = round(min(confs) * 100)
                    self.notifier.publish(
                        'quality',
                        f'Zilcho Subs: low confidence ({pct}%)',
                        f'Subtitles for {name} scored {pct}% (Poor). Preview & edit them in History & Quality.',
                    )
        elif status == 'failed':
            reason = job.get('error') or 'Check the job log for details.'
            self.notifier.publish('failed', 'Zilcho Subs: job failed', f'{name} failed: {reason}')
        if status in ('completed', 'failed', 'skipped', 'cancelled') and self.store.active_count() == 0:
            self.notifier.publish('finished', 'Zilcho Subs: queue finished', 'All queued subtitle and lyric jobs have finished.')

    def _finish_slot(self, slot_name):
        job_id, p, handle = self._slots.pop(slot_name)
        try:
            handle.close()
        except OSError:
            pass
        for temporary in (self.store.config / 'work').glob(job_id + '-*'):
            if temporary.is_dir() and not temporary.is_symlink():
                shutil.rmtree(temporary, ignore_errors=True)
        latest = self.store.job(job_id)
        if latest['status'] in ('running', 'cancelling', 'pausing'):
            self.store.update(
                job_id,
                status='failed',
                stage='Failed',
                error='Worker stopped unexpectedly; check the local job log. Memory limits may need adjustment.',
            )
            latest = self.store.job(job_id)
        self._notify_outcome(latest)

    def _desired_slots(self, settings):
        if settings.processing_mode == 'parallel':
            try:
                from . import hardware
                if hardware.facts().get('gpu_ready'):
                    return ('gpu', 'cpu')
            except Exception:
                pass
        return ('main',)

    def _spawn(self, slot_name, job):
        log_path = self.store.config / 'logs' / (job['id'] + '.log')
        env = os.environ.copy()
        env['ZILCHO_CONFIG'] = str(self.store.config)
        env['ZILCHO_MEDIA'] = str(self.root)
        if slot_name in ('gpu', 'cpu'):
            env['ZILCHO_WORKER_DEVICE'] = slot_name
        else:
            env.pop('ZILCHO_WORKER_DEVICE', None)
        env.pop('ZILCHO_PASSWORD', None)
        handle = log_path.open('ab')
        p = subprocess.Popen(
            [sys.executable, '-m', 'zilcho_subs.worker', job['id']],
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=env,
            start_new_session=os.name != 'nt',
        )
        self._slots[slot_name] = (job['id'], p, handle)
        self.process = p

    def loop(self):
        while not self.stop_event.is_set():
            try:
                # 1. Check active worker slots for completion or cancellation
                for slot_name in list(self._slots.keys()):
                    job_id, p, _handle = self._slots[slot_name]
                    if p.poll() is not None:
                        self._finish_slot(slot_name)
                    elif self.store.job(job_id)['cancel']:
                        self.terminate(p)
                        self.store.update(job_id, status='cancelled', stage='Cancelled')
                        self._finish_slot(slot_name)
                if not self._slots:
                    self.process = None

                # 2. Fill free slots if queue is running and inside allowed hours
                settings = self.store.settings()
                if not settings.paused and allowed_hour(settings, time.localtime().tm_hour):
                    wanted = self._desired_slots(settings)
                    for slot_name in wanted:
                        if slot_name in self._slots:
                            continue
                        # Don't run asset downloads in parallel with other jobs
                        if self._slots and slot_name != 'main':
                            running_kinds = {self.store.job(jid)['kind'] for jid, _, _ in self._slots.values()}
                            if not running_kinds <= {'subtitle', 'lyrics', 'text'}:
                                continue
                        job = self.store.claim()
                        if not job:
                            break
                        self._spawn(slot_name, job)

                self.stop_event.wait(0.25 if self._slots else 1.0)
            except Exception as error:
                log.exception('Queue loop failed')
                self.stop_event.wait(2)

        # Graceful shutdown: terminate any still-running workers
        for slot_name in list(self._slots.keys()):
            job_id, p, _handle = self._slots[slot_name]
            self.terminate(p)
            self.store.update(job_id, status='failed', stage='Interrupted')
            self._finish_slot(slot_name)
        self.process = None
