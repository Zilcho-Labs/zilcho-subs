#!/bin/bash
set -euo pipefail
trap 'status=$?; if [ "$status" -ne 0 ] && [ -f /release-sources/build/whisper-cpp-build.log ]; then tail -n 60 /release-sources/build/whisper-cpp-build.log; fi; exit "$status"' EXIT
JOBS="$(nproc 2>/dev/null || echo 4)"
[ "$JOBS" -gt 6 ] && JOBS=6
export CMAKE_BUILD_PARALLEL_LEVEL="$JOBS"
mkdir -p /opt/zilcho-whisper/bin /release-sources/whisper /release-sources/build /whisper-work
python -c "
import json, subprocess
from pathlib import Path
import tarfile
lock = json.loads(Path('/build/native-lock.json').read_text(encoding='utf-8'))
wc = lock['whisper_cpp']
out = Path('/whisper-work/whisper.cpp')
subprocess.run(['git', 'init', str(out)], check=True)
def g(*a): subprocess.run(['git', '-C', str(out), *a], check=True)
g('remote', 'add', 'origin', wc['repository'])
g('fetch', '--depth=1', 'origin', wc['commit'])
g('checkout', '--detach', 'FETCH_HEAD')
if subprocess.check_output(['git', '-C', str(out), 'rev-parse', 'HEAD'], text=True).strip() != wc['commit']:
    raise SystemExit('whisper.cpp commit mismatch')
with tarfile.open('/release-sources/whisper/whisper-cpp-source.tar.gz', 'w:gz') as tar:
    tar.add(out, arcname='whisper.cpp', filter=lambda i: None if '.git' in Path(i.name).parts else i)
"
cd /whisper-work/whisper.cpp
cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_VULKAN=ON \
  -DGGML_NATIVE=OFF \
  -DBUILD_SHARED_LIBS=OFF \
  -DWHISPER_BUILD_EXAMPLES=ON \
  -DWHISPER_BUILD_TESTS=OFF \
  -DWHISPER_BUILD_SERVER=OFF 2>&1 | tee /release-sources/build/whisper-cpp-configure.log
cmake --build build --target whisper-cli -j"$JOBS" > /release-sources/build/whisper-cpp-build.log 2>&1
cp build/bin/whisper-cli /opt/zilcho-whisper/bin/whisper-cli
chmod 755 /opt/zilcho-whisper/bin/whisper-cli
/opt/zilcho-whisper/bin/whisper-cli --help | head -n 5
