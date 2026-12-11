# Zilcho Subs

**Local AI subtitles. Your media, your language.**

Zilcho Subs is a self-hosted web app that makes subtitle and lyric files for your own media library, entirely on your own machine. It runs in Docker (Unraid template included) on your processor, Vulkan graphics hardware (`/dev/dri`), or both working together, and writes standard `.srt` and `.lrc` files next to your media so Jellyfin, Emby, Plex and most players pick them up automatically. Nothing is uploaded to a cloud service, and there's no paid API.

Made by [Zilcho Labs](https://zilcholabs.com). Zilcho Subs is an independent project and isn't affiliated with Jellyfin, Emby, Plex, OpenAI, SYSTRAN or Argos Translate.

## What it does

- **Subtitles from speech.** Listens to a video's audio with a local Whisper model (`faster-whisper` on CPU and `whisper.cpp` Vulkan on GPU) and writes a selectable `.srt` track. Each line is timed from the words actually heard, and stays on screen long enough to read.
- **Graphics + Processor acceleration.** Pass `/dev/dri` to unlock Vulkan graphics acceleration (Intel UHD/Iris/Arc, AMD Radeon, or NVIDIA). Choose **Graphics + Processor together** (default when graphics is ready: both team up on the current video for up to 2–2.8x faster speed), **2 jobs at once (1 GPU + 1 CPU)**, **Graphics only** (keeps CPU load near zero), or **Processor only**, with automatic CPU fallback.
- **Translation.** English output can come straight from the speech model. Other languages use local, offline Argos-format translation packs. Japanese, Korean and Chinese audio were the first focus; other languages depend on the speech model and packs you install.
- **Translate existing subtitles.** Upload or pick an `.srt` file and translate it. No speech model is needed, and the original timing is kept exactly.
- **Dialogue cleanup (optional).** Removes background noise such as crowds, chanting, music and effects before listening, so lines buried in loud scenes are picked up. Uses DeepFilterNet3 (an 8 MB download). Videos only.
- **Sound captions (optional).** Adds captions such as `[Dog barking]` to English subtitles using a small local sound classifier.
- **Add word timing to lyrics you already have.** Adds `Song.words.lrc` for karaoke-style players
  without changing your words. It runs on the processor and can take several minutes a song.
  A plain `Song.txt` with no `.lrc` works too: your words are lined up with the song to make `Song.lrc` and
  `Song.words.lrc`.
- **Song lyrics.** Makes `.lrc` lyric files for music, line by line and optionally word by word for karaoke-style players. Lines follow the song's phrases.
- **Accounts, two-step codes & notifications.** First start generates a one-time setup code to create your **Super Admin** account. Add Admin or User accounts, protect accounts with TOTP two-step authenticator apps and backup codes, reset forgotten passwords by email, and send job/error alerts over SMTP email or 20+ messaging services via Apprise.
- **A queue that's easy to manage.** Pause, reorder, retry and "run next"; an interrupted video resumes from its last finished part. Set processing hours, view coverage and watch folders under **Library status**, and optionally notify Jellyfin, Emby or Plex when new files are ready ([docs/MONITOR-LIBRARY.md](docs/MONITOR-LIBRARY.md)).
- **Your files are never changed.** Videos, songs and subtitle or lyric files that you (or another app) made are never modified or overwritten. New subtitles are always new files; regenerating makes a new version. Lyric files that Zilcho Subs made itself are updated in place when you make them again, unless you've edited them, in which case they're yours and left alone.

## Install

You need a Linux x86-64 Docker host with enough memory for the speech model you pick (the default container memory limit is 6 GB; processor threads are not limited). Speech models and translation packs are downloaded only when you ask for them in the app.

### Unraid

1. Install **Zilcho Subs** from Community Applications (or copy `unraid/zilcho-subs.xml` to `/boot/config/plugins/dockerMan/templates-user/my-zilcho-subs.xml`).
2. Set these, then click **Apply**:
   - **Media Library:** your final, imported media folder (e.g. `/mnt/user/data/media`).
   - **App Data:** persistent config folder (e.g. `/mnt/user/appdata/zilcho-subs`).
   - **Graphics Device (optional):** `/dev/dri` for Intel/AMD Vulkan acceleration (or leave empty for processor only).
   - **Port**, **PUID/PGID** (to match your media permissions) and **TZ**.
3. Open the Web UI at `http://SERVER-IP:8765`, read the one-time **Setup Code** from the container log (or `/config/setup-code.txt`), and create your **Super Admin** account.

Unraid shows shares as `\\SERVER\share` on Windows. In Docker they're host paths such as `/mnt/user/...`, so check the real path in Unraid before mapping a folder.

### Docker Compose

1. Copy `.env.example` to `.env`, set the real host folders (and optional `/dev/dri`), and never commit `.env`.
2. Run `docker compose up -d`. `compose.yaml` can also build the image from source with `docker compose build`.
3. Open `http://SERVER:8765`, enter the one-time setup code from `docker compose logs` (or `/config/setup-code.txt`), and create your Super Admin account.

If you ever lock yourself out of the Super Admin account, run `docker exec Zilcho-Subs python -m zilcho_subs --reset-super` to issue a fresh setup code without touching your library or settings.

## First run

1. Open **Library** and check that your folders appear (add them under **Settings → Collections** first if needed). Start with one short video.
2. Open **Models & Languages** and download a speech model. **tiny** is quick for a first test; **medium** (the default setting) is much more accurate. If graphics acceleration is active, Zilcho Subs automatically downloads the matching GGML weight file when needed.
3. In **Settings → Hardware**, confirm your **Processing mode** (**Graphics + Processor together** is selected automatically when `/dev/dri` Vulkan graphics is detected) and **CPU threads**.
4. Pick the audio language (or auto) and target subtitle languages, then press **Make subtitles** on a video or tick whole folders. When it finishes, preview the result, then refresh your Jellyfin/Emby/Plex library.
5. Once you're happy, open **Library status**: **Coverage** shows what's missing, **File results → Scan now** checks files, and **Watching** turns on automatic checks.

## Files it writes

| Source | Result |
|---|---|
| `Show S01E01.mkv` | `Show S01E01.en.AI.srt`; regenerating or editing makes `Show S01E01.en.AI.2.srt`, and so on |
| `Song.flac` | `Song.lrc` (line-synced lyrics), `Song.txt` (plain lyrics), `Song.words.lrc` (word-by-word) |

- **Existing tracks:** subtitle languages that already have a full track are skipped by default.
- **Lyric files:** if a song already has its own `Song.lrc`, new lyrics are saved as `Song.AI.lrc` instead. Making lyrics again replaces the files Zilcho Subs wrote, unless you've edited them since.
- **Word timing in `Song.lrc`:** a setting can put the word-by-word timing into `Song.lrc` itself, for players that only read that file.
- **Editing:** subtitles and lyrics can be previewed and edited in the app.

App data (`/config`) holds settings, accounts, the job queue, models, translation packs, logs and caches. Clearing old caches and logs is up to you; stop the container first.

## The Library

Folders show as cards coloured by what is done inside them: grey none, blue some, green all, yellow waiting in the queue, red a problem. Click any legend pill to filter folders, use the search box above the folders to jump straight to any file, or toggle **Hide completed**. Tick folders and press **Make subtitles & lyrics** to queue what is missing; you see the numbers first, nothing is replaced, and the queue holds 500 jobs. **Add word timing** does the same for karaoke-style lyrics: songs with line-by-line lyrics are timed with their words kept, and a tick box (off by default) also makes new lyrics for songs that have none.

## Connect other apps

In **Settings → API keys**, create a named key for each app such as **Zilcho Forge Media**. A key is shown only once when created and stored as a one-way hash; delete any you no longer want. A key works only on `/api/external/*` (via `X-Api-Key`): testing the connection, requesting subtitles for a video inside your collections, and reading that request's progress. It cannot sign in, change settings, or touch files.

## Good to know

- Speech recognition makes mistakes, especially with music, overlapping voices, names and short lines. **Dialogue cleanup** in Settings helps with lines buried under crowds or music.
- Subtitle input for translation is UTF-8 `.srt` up to 2 MB. Image-based subtitles (PGS/VobSub), ASS styling and OCR of on-screen text aren't supported.
- Check **About & Licences** in the app footer at any time for version info, licence texts, and FFmpeg build details.

## Development

Python 3.11+:

```sh
python -m venv .venv
# Activate the environment for your OS, then:
pip install -e '.[test]'
pytest -q
node --check zilcho_subs/static/app.js
```

The tests use temporary synthetic media and fake inference. They don't download models or contact any server. The Dockerfile is the supported Linux build: it compiles FFmpeg, PyAV, CTranslate2, NumPy, and Vulkan `whisper.cpp` from recorded, pinned sources on Debian Trixie.

Each release ships with a matching source package: the source code of every component in the image, its licenses, and build records, published on the GitHub Releases page next to the image.

## Licenses and credits

Zilcho Subs is licensed under the **GNU General Public License v3.0 or later** ([LICENSE](LICENSE)). It is built on [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT), CTranslate2, FFmpeg (LGPL-2.1-or-later), the Argos Translate model format, FastAPI, Apprise and many other open-source projects. Each keeps its own license: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the app's **About & Licences** dialog. Speech models, translation packs and the sound classifier are downloaded from their providers on request, under their own terms.
