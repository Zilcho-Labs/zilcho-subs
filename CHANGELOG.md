# Changelog

What changed in each version of Zilcho Subs, newest first. The version shown in
the app's footer comes from `zilcho_subs/__init__.py`. How and when to raise it
is in [VERSIONING.md](VERSIONING.md).

## 1.6.0 (December 11, 2026)

- **Your own plain lyrics (`Song.txt`) are now used.** When a song has a `Song.txt` but no `.lrc`, Add word timing
  listens to the song, finds your lines in it, and makes `Song.lrc` (line-synced) and `Song.words.lrc` (word by
  word) from your exact words instead of guessing new ones. Section tags like `[verse]` and blank lines are
  ignored. `Song.txt` is never changed. If too few of your words can be found in the song, nothing is written.
  A song that already has a `.lrc` or `.AI.lrc` works as before.

## 1.5.4 (December 6, 2026)

- **Lyrics with words but no times are no longer skipped by word timing.** When a song's `.lrc` holds lyric text
  without line times, it is kept as it is, and Zilcho Subs makes timed lyrics with word timing beside it
  (`Song.AI.lrc` and `Song.words.lrc`). Pressing Add word timing again uses whichever file has real times.

## 1.5.3 (December 6, 2026)

- **Word timing no longer repeats on empty lyrics.** A lyrics file that is blank or holds only tag lines (like
  `[ti:Title]`) is replaced by the new lyrics instead of being left beside them, so it is not found empty again.
  A lyrics file with words but no times is left alone, and pressing Add word timing again while new lyrics for
  that song are being made no longer queues a second job.

## 1.5.2 (December 6, 2026)

- **An empty lyrics file is always fixed.** Pressing Add word timing on a song whose lyrics file is empty now
  makes new lyrics with word timing every time, from any button. The "Also make lyrics" box is only needed for
  songs with no lyrics file at all.

## 1.5.1 (December 6, 2026)

- **Word timing fixes empty or missing lyrics itself.** When you add word timing to a song whose lyrics file is
  empty or missing, Zilcho Subs now makes new lyrics from the song and adds word timing in the same pass, instead
  of skipping it. The song's Add word timing buttons always do this; the folder button does it when "Also make
  lyrics" is ticked.

## 1.5.0 (December 6, 2026)

- **Purple folders for sing-along music.** A folder glows **purple** when every song in it is word-by-word
  (enhanced) or instrumental, on top of everything having lyrics or subtitles. Green still means every video has
  subtitles and every song has lyrics. A green folder now says how many songs are not word-by-word yet, cards
  show how many songs are word-by-word, and the colour row has a Purple filter.
- **Two ways to hide finished folders.** "Hide completed" is now a choice: **Completed (lyrics and subtitles)**
  hides green and purple folders; **Completed and word-by-word** hides purple folders and green folders that
  have only videos (a movie or show cannot be word-by-word), but keeps a green folder that has music which is not
  word-by-word yet. The same choice applies to files in the list. Your old setting carries over.

## 1.4.0 (December 6, 2026)

- **Look up song lyrics online first (off by default).** In Settings, tick **Look for song lyrics online
  first (LRCLIB)**. Before listening to a song, Subs asks lrclib.net, a free lyrics site, for its lyrics. When
  it is on, only the song's title, artist, album and length (from its tags) are sent: no file names, folders,
  audio or account details. A match with line times is saved as Song.lrc and Song.txt; a song the site lists as
  instrumental is marked instrumental; no match, or no connection, and Subs makes the lyrics itself as before.
  If "Also save word-by-word song lyrics" is ticked (it is by default), Subs then queues word timing for the
  lyrics it just downloaded, so you get the word-by-word file from the real words.

## 1.3.0 (December 6, 2026)

- **Instrumental songs.** When Subs listens to a song and finds no singing, it no longer calls that a failure: the song is marked instrumental (purple tag), counts as done (including in Library status), and its folder can turn green. Nothing is written next to your music. You can also mark or clear a song yourself (with a `?` explanation), and running Make lyrics clears the mark automatically if singing is found.
- **Easier Library and History pages (Forge parity).** Ticking folders or using the new tap-anywhere **Select Folders** mode shows a responsive bottom action bar (Make subtitles & lyrics, Add word timing, Clear) that stays clear of the mobile Queue button, plus a floating **Jump to Top** button on long folder lists. Empty subfolder sections hide inside leaf folders, the side Queue now has quick Move up / Resume / Cancel buttons, tooltips stay on-screen automatically, phone headers and folder rows are more compact, and History has All / Running & waiting / Done / Failed filters with tidy `More ▾` menus and optional `Select jobs` checkboxes.

## 1.2.1 (December 5, 2026)

- **Privacy fix: usage reporting to Microsoft is switched off.** ONNX Runtime, a component used for
  speech work, has its own telemetry that is on unless switched off, and Zilcho Subs did not switch
  it off. In a test of 1.2.0 it looked up `mobile.events.data.microsoft.com` and saved a device ID.
  What the reports contain has not been checked. Update to stop it. Files it already saved are in
  `cache/Microsoft` inside the app data folder; you can delete that folder while the app is stopped.

## 1.2.0 (December 5, 2026)

- **Add word timing for whole folders.** Tick folders and press **Add word timing**. You see how
  many songs will be timed first, and can also have new lyrics made for songs that have none
  (off unless you tick it). Videos and songs already timed word by word are left alone.

## 1.1.0 (December 5, 2026)

- **Add word timing, keep my words.** For a song whose `.lrc` lights up a line at a time, Library
  now has **Add word timing** (one song or the selected songs). Your words and line times stay the
  same; only `Song.words.lrc` is added. Lines it can't time stay line by line, and it warns when
  lines are packed too close to be sung (the file may be for another version of the song).

## 1.0.0 (November 28, 2026)

- **First major release (`1.0.0`).**
- **GPL-3.0-or-later licence & About dialog.** Zilcho Subs is now licensed under the GNU General
  Public License v3.0 or later, with a footer **About & Licences** dialog showing the licence,
  third-party notices, and FFmpeg build details.
- **Accounts, roles, two-step codes & notifications.** Replaces the single environment-variable
  password with full accounts: one-time setup code for the Super Admin, Admin and User roles,
  strong password rules with a live strength meter, two-step authenticator codes with backup codes,
  forgot-password reset links, and full email + messaging notifications (via Apprise). Existing API
  keys for Zilcho Forge continue working.
- **Graphics + Processor acceleration.** Detects Vulkan-capable graphics (Intel built-in graphics,
  Intel Arc, AMD, NVIDIA via `/dev/dri`) and lets you choose **Graphics + Processor together**
  (team up on one video at a time — default when graphics is available — or run 2 jobs in
  parallel: 1 GPU + 1 CPU), **Graphics only**, or **Processor only**, with automatic fallback to
  the processor if graphics is unavailable.
- **Decluttered interface.** Streamlined 7-tab layout, collapsible quick-options bar and search box
  above the glowing folders, clickable colour legend filters, combined Models & Languages tab,
  History & Quality tab, and Settings category filter buttons in a unified ocean-navy and teal
  glass theme.

## 0.17.1 (November 27, 2026)

- **Faster folder colours.** The Library shows the last count at once and renews it in the
  background, and counts once when the app starts. Cards say **Counting…** until the first
  count is in.

## 0.17.0 (November 27, 2026)

- **New layout:** a top bar with your numbers, tabs across the top, and the queue beside the
  page. The Library opens first.
- **Folder cards** coloured by what is done, with **Hide completed**.
- **Make subtitles & lyrics** for whole folders: you are told how many before they are queued.
- **CPU threads:** new installs no longer limit the processor. Settings lists every number
  your server offers and starts on the recommended one (half, from four threads up). Older
  installs: remove `--cpus=2` from Extra Parameters.
- The Library's typed-path box is gone: use the folder cards and **Back**. The search box
  below looks through every folder of the chosen collection.
- **Named API keys:** make one per app, copy it when it is made, and delete the ones you no
  longer want. Keys are still not saved. A key made earlier keeps working.

## 0.16.1 (November 27, 2026)

- **New icon:** the teal ZL icon with the glowing border.

## 0.16.0 (November 26, 2026)

- **API key for other apps.** In Settings you can create a key that lets Zilcho
  Forge ask for subtitles and follow their progress. It can do nothing else, is
  shown only once, and can be replaced or removed.

## 0.15.1 (November 26, 2026)

- **New look.** The new metal ZL icon replaces the old film-strip logo, and
  highlights are now teal to match it.

## 0.15.0 (November 22, 2026)

- **Translate subtitles: Browse for the video.** **Attach to a video
  (optional)** now has **Browse…** and **Clear** buttons. Browse opens a
  picker that starts beside the chosen SRT, lists folders and videos from your
  collections, and fills the path when you click a video. Typing the path still
  works, and leaving it empty queues the translation without a video. The
  server now also refuses a video that is outside every collection.

- **Libraries are now called Collections.** The section in Settings is
  **Collections**, and the selector on Library, Library status and Queue >
  Completed is labelled **Collection** with **All collections** plus your saved
  names. The page names **Library** and **Library status** stay, and so do the
  All / Videos / Songs buttons. Saved names, folders, the remembered choice and
  the **Everything (main folder)** collection are unchanged. Only wording
  changed; the API (`/api/libraries`, `?library=`) works as before.

- **Translate subtitles: pick the target by name.** The target-code box is now
  a **Target language** dropdown (for example "Spanish (es)") listing every
  language reachable from the original language through your installed
  Language packs, including non-English ones and chained routes. It refreshes
  when you change the original language or finish installing a pack. With no
  choices it says so and points to **Language packs**. The server also checks
  that the route exists. One target per submit.

- **Embedded subtitles and lyrics are detected.** Library and Library status
  now look inside video files for subtitle tracks (including MKV) and inside
  songs for lyrics tags (mp3, flac, m4a, ogg, opus, wma). Chips show where each
  language comes from, for example **Subs: en (embedded), es (file)**, plus
  **Embedded only**, **Embedded + file**, **Lyrics: embedded** and **Scan
  failed** with **Retry scan**. Files are looked at only when needed (the files
  on screen, changed files during scanning, or the new **Check inside files**
  button in Coverage), and the answers are remembered, so opening a page never
  scans the whole collection. Coverage and **Generate missing** count a
  subtitle track as present only when **Skip existing** is on; untagged tracks
  show **Language unknown** and never count; embedded lyrics count as lyrics
  but not as enhanced lyrics; a file that could not be read is counted by its
  files alone. Nothing in your media is changed.

- **Known limits.** Picture-based subtitle tracks (such as PGS) are shown but
  are not text and are labelled as image subtitles. Embedded lyrics are never
  counted as word-by-word lyrics.

## 0.14.0 (November 22, 2026)

- **Confidence bar on finished jobs.** In Queue > Completed the column is now
  **Transcription confidence**: a percentage with a bar that shades red to green.
  It only shows how sure the speech model was; translated languages reuse that
  number and it is not a translation-accuracy score. Jobs made before 0.10.0 and
  SRT-only translations show **no score**. The bands are unchanged (Excellent 95+,
  Good 90-95, Fair 85-90, Poor under 85). Every finished file has a **Preview**
  button that opens that language's subtitles.

## 0.13.0 (November 22, 2026)

A new sidebar: 11 entries became 8. Nothing was removed; features moved.

- **One Library page.** Media library and Song lyrics are now one **Library**
  page: a library dropdown (remembered between visits), a search box that
  searches file names across the whole chosen library, the folder browser, and
  All / Videos / Songs buttons. Every row has its own button (Make subtitles for
  a video, Make lyrics for a song). The audio stream box and the two
  Regenerate boxes are in an **Options** fold. You can tick videos and songs
  together; they are queued as the right kind of job.
- **Library status.** Monitor and Coverage are now one page, **Library status**,
  with a switch for **Coverage** (opens first), **File results** and
  **Watching**. The library you pick carries across the whole page.
- **Buttons where you need them.** Each coverage row now says, for example,
  "Generate missing English subtitles (12 videos)". **Retry N failed files**
  sits next to the Show filter in File results and is hidden when nothing
  failed. "Make missing subtitles" and "Make missing lyrics" follow the
  library you picked (all libraries when you picked All libraries).
- **Settings** now holds the Libraries manager and the Media servers panel.
  **Subtitle quality** moved to **Queue > Completed**.
- New read-only `GET /api/library/search` (file-name search over a library).

## 0.12.0 (November 20, 2026)

- **Pick library folders by browsing.** In the Libraries panel on the Monitor
  page, click **+ Add folder** and click through your media folders in a
  popup. When you are inside the one you want, click **Add this folder**
  (everything inside it is included). Click **+ Add another folder** to add
  more, and the x on a folder to remove it. No more typing folder names.
- **No duplicate "Library" in the dropdowns.** The library made for you on
  upgrade (your whole main folder) is now called "Everything (main folder)" in
  the Libraries panel and no longer appears in the Library dropdowns, because
  "All libraries" already means the same. Delete it once your own libraries
  are set up and "All libraries" shows just those.

## 0.10.0 (November 20, 2026)

- **Named libraries (behind the scenes).** The folders you watch are now
  grouped into named libraries (Movies, TV, Music...), each with one or more
  folders; one can be marked "whole folder" for your main media folder. Your
  current folders become one library automatically. Files outside every
  library no longer show up on any list, search, Monitor, Coverage or Quality
  page, and those pages can look at one library with `?library=`. The
  libraries screen itself comes next.
- **Libraries screen and library picker.** On the Monitor page, make, rename
  and delete libraries (a name plus its folders, or "use my whole main folder",
  which warns that searching it scans the entire folder). Deleting a library
  asks first and never deletes files. Media library, Song lyrics, Monitor,
  Coverage and Subtitle quality each have a Library dropdown ("All libraries"
  by default) that remembers your last choice. The old "Folders to watch" box
  is replaced by this screen.
- **New Subtitle quality page.** Every subtitle file a finished job wrote, with
  its word count, segments (subtitle lines), how sure the speech model was
  ("Confidence: 98.1%") and a rating: Excellent (95% and up), Good (90–95%),
  Fair (85–90%) or Poor (under 85%). Filter by rating to find the files worth
  checking first.
- Confidence is recorded from now on while a job listens to speech; the
  subtitles themselves come out exactly as before. Files made before 0.10.0
  and translated SRT uploads show words and segments only ("not recorded").
- Editing a subtitle updates its counts and keeps its confidence.
- **New Coverage page.** See how much of your library has subtitles in each
  language ("English Subs 97%", "Spanish Subs 64%"), lyrics, and enhanced
  word-by-word lyrics, with a bar for each. One click on "Generate Missing
  Spanish" (or Lyrics, or Enhanced Lyrics) queues a normal job for every file
  that lacks it. Files already in the queue aren't added twice, and existing
  subtitle and lyric files are never replaced.
- **Emby and Plex links, next to Jellyfin.** On the Monitor page, under
  Media servers (optional), you can now also connect Emby or Plex. When new
  subtitles or lyrics are made, Zilcho Subs asks the server to look at just
  that folder, so they show up straight away. Each one is off until you fill
  it in, and the key or token never leaves Zilcho Subs.

## 0.11.0 (November 20, 2026)

- Release of the merged feature set: the list pages overhaul (0.9.0), the
  subtitle quality and coverage pages (0.10.0), and named libraries
  (0.10.0). Every page now defaults to "All libraries" and only shows the
  files from the library you choose.
- Test builds are named `0.11.0-rc.<GitHub run number>`.

## 0.9.0 (November 20, 2026)

- **See what each file has at a glance.** Media library rows show the
  subtitle languages next to each video ("Subs: en, es") and which of your
  languages are missing, or "Subs: missing". Song lyrics and Monitor library
  rows show "Lyrics: yes" and "Enhanced: yes" (word-by-word lyrics, in
  Song.words.lrc or inside Song.lrc), or "Lyrics: missing".
- **Search as you type** on Media library, Song lyrics and Monitor library:
  type `C` to see Cat, Core and Clip, `Co` to see just Core. Best matches come
  first. Media library and Song lyrics search the folder you're in; Monitor
  library searches the whole checked library.
- **Filters:** show only videos missing a chosen subtitle language, or songs
  missing lyrics (or word-by-word lyrics). **Sort** by name or by what's missing.
- **Pages:** 20 results a page with page numbers, Next page and Last page. The
  gear button next to the filter sets how many per page (0 = everything on one
  page); each page remembers its own choice in this browser.
- **Select and queue many files at once:** tick the files you want (or Select
  page / Select all), then **Queue selected**. Media library and Song lyrics also
  have **Queue all** for everything shown. These make the same jobs as the
  per-file buttons, so nothing already there is replaced.
- **Manage many queue jobs at once:** every job on the Queue page has a tick
  box, including waiting and running ones. Select all, Select waiting &
  running, Select finished and Clear selection sit above the list (all
  always shown; greyed out when they would do nothing). Click "3 selected"
  to list only the ticked jobs. Then **Cancel selected**, **Remove selected**
  or **Archive selected**. A message
  says how many changed ("3 jobs cancelled."). Cancelling more than one asks
  first.
- Alternating blue rows, a highlighted row for selected files, and a proper
  **Up one folder** button. Folders with up to 5,000 items are listed (was 1,000).

## 0.8.0 (November 19, 2026)

- New: **optional Jellyfin link** on the Monitor library page. Enter your
  Jellyfin address and an API key, and Zilcho Subs tells Jellyfin which folder
  has new subtitles or lyrics as soon as a job finishes, so they show up without
  waiting for Jellyfin's own scan. You can also have it ask Jellyfin to rescan
  its libraries after a full check. Leave it empty if you don't use Jellyfin;
  nothing is sent anywhere. **Test connection** checks the address and key, and
  the key is never shown again after saving.
- The status card in the sidebar now always shows how many items are missing,
  how many jobs are waiting in the queue and when the library was last checked,
  and warns if Jellyfin can't be reached. The browser tab shows a count of
  finished results you haven't dismissed yet.

## 0.7.0 (November 19, 2026)

- New: **Monitor library**. A new page checks your media folder for videos
  without subtitles and songs without lyrics, lists what it found, and queues the
  missing ones with one click (**Make missing subtitles**, **Make missing
  lyrics**) or automatically while watching is on. Songs are only done
  automatically if you tick that option.
- A status card in the sidebar shows what the monitor is doing ("Watching…",
  "Paused", "3 items generated, 1 failed") on every page, and keeps the results
  until you dismiss them.
- It never changes, replaces or re-makes a file that's already there, waits for
  new files to finish copying, and uses the normal queue, so still only one job
  runs at a time. It now keeps checking while a long job runs.
- Library watching, processing hours and "skip existing subtitles" moved from
  Settings to the Monitor library page. New installs check every 60 seconds.

## 0.6.0 (November 19, 2026)

- New: **Dialogue cleanup** for video subtitles. With it turned on in Settings,
  Zilcho Subs removes background noise such as crowds, chanting, music and effects
  before listening, so lines buried in loud scenes are picked up. In a test on a
  loud anime scene it found 11 subtitles where there were 5, including a line the
  normal pass missed completely. Download **Dialogue cleanup** (8 MB) in Speech
  models first. It adds about a minute per episode on the CPU.
- It uses DeepFilterNet3 (MIT or Apache-2.0) on ONNX Runtime, already part of the
  app, so the image doesn't grow. It's for speech only, so song lyrics never use it
  (it would remove the singing too). Sound captions still listen to the original audio.
- Cleaned and uncleaned transcripts are cached separately, so switching it on or
  off never mixes them up, and your existing cached transcripts stay valid.

## 0.5.2 (November 18, 2026)

- Song lyrics follow the song's phrases. Lines used to be cut every 40 or so
  characters, so a line often ended with the first word of the next phrase
  ("...break my bones But" / "this feels like..."). Lines now break where a new
  phrase starts, using the singer's pauses, punctuation and the capital letter the
  speech model puts at each phrase start. A line can run up to 52 characters to
  finish a phrase, and never ends on words like "the" or "on".
- A lone "Thank you (very much)" heard long after the singing stops is no longer
  added to the end of a song.
- To fix songs done before: tick "Make lyrics again" and run them. The speech
  recognition is reused, so it only takes seconds per song.

## 0.5.1 (November 18, 2026)

- New setting: **Put the word-by-word timing in Song.lrc itself.** Some players
  (Jellyfin, which Zilcho Player uses) only read `Song.lrc`, so word-by-word karaoke
  needs the timing there. Off by default, because some older players show the word
  times as text. `Song.words.lrc` and `Song.txt` are still written as before.
- The lyrics editor shows plain text even when `Song.lrc` has word timing, and lines
  you don't change keep their word times when you save.

## 0.5.0 (November 17, 2026)

- New **Song lyrics** section: pick a song and Zilcho Subs writes synced
  lyrics next to it for music apps that show lyrics while a song plays:
  `Song.lrc` (line by line, used by Jellyfin and most players), `Song.txt`
  (plain lyrics) and `Song.words.lrc` (word by word, for karaoke-style
  players; can be turned off in Settings).
- Lyrics you already have are never overwritten: new ones go to
  `Song.AI.lrc` instead. Songs themselves are never changed.
- **Preview & edit lyrics** on a finished job to fix misheard words before
  your music apps use them.
- New setting: **Song lyrics language** (auto listens to the middle of the
  song, past any instrumental intro).

## 0.4.0 (November 17, 2026)

- Select jobs: tick finished jobs (or "Select all finished") and remove,
  archive or restore just those.
- Removing jobs no longer asks first, since it only clears the list. It still
  asks when a translated SRT exists only inside the app.
- CPU threads now take effect for every job that starts or resumes after you
  change the setting. Before, jobs kept the value from when they were queued.

## 0.3.0 (November 17, 2026)

- Tidy up the job list: finished jobs (completed, failed, skipped, cancelled)
  can be archived, restored or removed, one at a time or all at once
  ("Archive completed", "Clear failed", "Remove all archived"). Removing a job
  only takes it off the list; subtitle files and videos are never deleted.
- The About page links to zilcholabs.com.

## 0.2.1 (November 16, 2026)

- New blue, cyan and violet branding inspired by the owner's Copilot artwork, with a refreshed sign-in screen, app icon and About header.

## 0.2.0 (November 16, 2026)

- Readable subtitle timing: lines stay up long enough to read and no longer
  show text nobody said (PR #2).
- Optional sound captions such as [music] and [laughter] (PR #2).
- Word timing fixed for words that touch, and long lines split at sentence
  ends, commas or before joining words (PR #3).
- The version number now goes up with each change, and test builds are named
  after it (`0.2.0-rc.<build>`).

## 0.1.0 (November 15, 2026)

- First private test version: local subtitle generation, SRT translation,
  queue controls (pause, hold, Run next), resume after a restart and the
  Unraid template.
