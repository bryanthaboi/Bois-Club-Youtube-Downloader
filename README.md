# Bois Club YouTube Downloader

<img src="./logo.png">

[![Build and Release](https://github.com/bryanthaboi/Bois-Club-Youtube-Downloader/actions/workflows/build.yml/badge.svg)](https://github.com/bryanthaboi/Bois-Club-Youtube-Downloader/actions/workflows/build.yml)

Tiny tkinter GUI around `yt-dlp` and `spotDL`. Paste a YouTube URL, pick
**Audio (MP3)** or **Video (highest quality MP4)**, and hit Download.

Select **Spotify playlist / album / track**, or paste a public Spotify link,
to download matching audio from YouTube as tagged MP3s with cover art.
Spotify supplies the track list and metadata; audio matches may differ or be
unavailable. Existing files are skipped and failed tracks are listed at the end.
Private playlists and Spotify login are not supported in this GUI.

## Install

Grab the latest build from [Releases](https://github.com/bryanthaboi/Bois-Club-Youtube-Downloader/releases/latest):

- **macOS** — unzip `Bois-Club-Youtube-Downloader-macOS.zip`, drag the `.app` to
  `/Applications`. First launch: right-click → **Open** (ad-hoc signed).
- **Windows** — unzip `Bois-Club-Youtube-Downloader-Windows.zip` anywhere and run
  `Bois Club YouTube Downloader.exe`.

New source builds bundle FFmpeg, ffprobe, and Node.js. Existing release downloads
are not updated until a new release is built.

## Run from source

Requires Python 3.10+, FFmpeg (including ffprobe), and Node.js 22+ or a supported
Deno runtime on PATH. The JavaScript runtime solves YouTube playback challenges.

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade -r requirements.txt
.\.venv\Scripts\python.exe ytmp3.py
```

After setup, double-click `Run.cmd` to open the app without a console window.
Windowed app logs are saved to `%LOCALAPPDATA%\BoisClubDownloader\app.log`.

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade -r requirements.txt
.venv/bin/python ytmp3.py
```

To pick up fixes for future YouTube / Spotify changes, repeat the pip install
command with `--upgrade` and restart the app.

## Build locally

Install Node.js 22+ before building; the scripts bundle its executable along with
FFmpeg, ffprobe, spotDL, and the yt-dlp JavaScript solver package.

```bash
./Scripts/build_mac.sh           # -> dist/Bois Club YouTube Downloader.app
pwsh ./Scripts/build_windows.ps1 # -> dist/Bois Club YouTube Downloader/
```
