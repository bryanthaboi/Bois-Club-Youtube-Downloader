#!/usr/bin/env python3
import argparse
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

from yt_dlp import YoutubeDL


def find_tool(name: str):
    """Find bundled tools first, then tools installed on PATH."""
    filename = name + (".exe" if sys.platform == "win32" else "")
    root = Path(__file__).resolve().parent
    for directory in (Path(getattr(sys, "_MEIPASS", root)), root / ".ffmpeg", root):
        candidate = directory / filename
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def download_options(out_dir: str, mode: str):
    ffmpeg = find_tool("ffmpeg")
    if not ffmpeg or not find_tool("ffprobe"):
        raise RuntimeError("FFmpeg and ffprobe are required. Install FFmpeg and add its bin folder to PATH.")
    runtime = next(((name, path) for name in ("deno", "node") if (path := find_tool(name))), None)
    if not runtime:
        raise RuntimeError("YouTube downloads require Node.js (22 or newer) or Deno. Install one and restart the app.")
    opts = {
        "outtmpl": str(Path(out_dir) / "%(title)s [%(id)s].%(ext)s"),
        "ffmpeg_location": str(Path(ffmpeg).parent),
        "js_runtimes": {runtime[0]: {"path": runtime[1]}},
        "noplaylist": True,
        "noprogress": True,
        "quiet": True,
        "socket_timeout": 30,
        "windowsfilenames": sys.platform == "win32",
    }
    if mode == "video":
        opts.update({
            "format": "bestvideo*+bestaudio/best",
            "merge_output_format": "mp4",
            "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
        })
    else:
        opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192",
            }],
        })
    return opts


def spotify_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http") or parsed.hostname != "open.spotify.com":
        return False
    parts = parsed.path.strip("/").split("/")
    if parts and parts[0].startswith("intl-"):
        parts = parts[1:]
    return len(parts) == 2 and parts[0] in ("track", "playlist", "album") and parts[1].isalnum()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bois Club YouTube Downloader")
        self.geometry("640x390")
        self.minsize(640, 390)

        self.out_dir = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.url_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="audio")
        self.source_var = tk.StringVar(value="youtube")
        self.status_var = tk.StringVar(value="Paste a YouTube URL and hit Download.")
        self.progress_var = tk.DoubleVar(value=0.0)
        self._q: queue.Queue = queue.Queue()
        self._busy = False
        self._status_base = self.status_var.get()
        self._status_at = time.monotonic()

        self._build_ui()
        self.after(100, self._drain_queue)

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        frm_source = ttk.Frame(self)
        frm_source.pack(fill="x", **pad)
        ttk.Label(frm_source, text="Source:").pack(side="left")
        for label, value in (("YouTube", "youtube"), ("Spotify playlist / album / track", "spotify")):
            ttk.Radiobutton(frm_source, text=label, variable=self.source_var, value=value,
                            command=self._update_source).pack(side="left", padx=8)

        frm_url = ttk.Frame(self)
        frm_url.pack(fill="x", **pad)
        ttk.Label(frm_url, text="URL:").pack(side="left")
        entry = ttk.Entry(frm_url, textvariable=self.url_var)
        entry.pack(side="left", fill="x", expand=True, padx=(6, 0))
        entry.focus_set()

        frm_dir = ttk.Frame(self)
        frm_dir.pack(fill="x", **pad)
        ttk.Label(frm_dir, text="Save to:").pack(side="left")
        ttk.Entry(frm_dir, textvariable=self.out_dir).pack(
            side="left", fill="x", expand=True, padx=(6, 6)
        )
        ttk.Button(frm_dir, text="Browse…", command=self._choose_dir).pack(side="left")

        frm_mode = ttk.LabelFrame(self, text="Format")
        frm_mode.pack(fill="x", **pad)
        ttk.Radiobutton(
            frm_mode,
            text="Audio (MP3)",
            variable=self.mode_var,
            value="audio",
            command=self._update_button_label,
        ).pack(side="left", padx=(10, 16), pady=4)
        self.video_radio = ttk.Radiobutton(
            frm_mode,
            text="Video (highest quality MP4)",
            variable=self.mode_var,
            value="video",
            command=self._update_button_label,
        )
        self.video_radio.pack(side="left", pady=4)

        self.source_hint = ttk.Label(self, text="Paste a YouTube video link.", wraplength=610)
        self.source_hint.pack(fill="x", **pad)

        frm_btn = ttk.Frame(self)
        frm_btn.pack(fill="x", **pad)
        self.btn = ttk.Button(frm_btn, text="Download MP3", command=self._start)
        self.btn.pack(side="left")
        ttk.Button(frm_btn, text="Open folder", command=self._open_folder).pack(
            side="left", padx=(6, 0)
        )

        ttk.Progressbar(
            self, variable=self.progress_var, maximum=100.0
        ).pack(fill="x", **pad)

        ttk.Label(self, textvariable=self.status_var, wraplength=610, anchor="w").pack(
            fill="x", **pad
        )

        self.bind("<Return>", lambda _e: self._start())

    def _update_button_label(self):
        self.btn.config(
            text="Download Spotify MP3s" if self.source_var.get() == "spotify" else
                 ("Download MP3" if self.mode_var.get() == "audio" else "Download MP4")
        )

    def _update_source(self):
        is_spotify = self.source_var.get() == "spotify"
        if is_spotify:
            self.mode_var.set("audio")
        self.video_radio.config(state="disabled" if is_spotify else "normal")
        self.source_hint.config(text=(
            "Spotify: paste a public playlist, album, or track link. Audio is matched on YouTube; tags and cover art come from Spotify."
            if is_spotify else "Paste a YouTube video link."
        ))
        self._update_button_label()

    def _choose_dir(self):
        d = filedialog.askdirectory(initialdir=self.out_dir.get() or str(Path.home()))
        if d:
            self.out_dir.set(d)

    def _open_folder(self):
        path = self.out_dir.get()
        if not path or not Path(path).exists():
            return
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", path])

    def _start(self):
        if self._busy:
            return
        url = self.url_var.get().strip()
        if not url:
            messagebox.showinfo("Missing URL", "Paste a YouTube or Spotify URL first.")
            return
        source = self.source_var.get()
        if spotify_url(url):
            source = "spotify"
            self.source_var.set(source)
            self._update_source()
        elif source == "spotify":
            messagebox.showerror("Invalid Spotify URL", "Paste a public open.spotify.com playlist, album, or track link.")
            return
        try:
            if not self.out_dir.get().strip():
                raise ValueError("Choose a folder to save your download.")
            out = Path(self.out_dir.get()).expanduser().resolve()
            out.mkdir(parents=True, exist_ok=True)
        except (OSError, ValueError) as e:
            messagebox.showerror("Invalid download folder", str(e))
            return

        self._busy = True
        self.btn.config(state="disabled")
        self.progress_var.set(0.0)
        self.status_var.set("Starting…")
        self._status_base = "Starting…"
        self._status_at = time.monotonic()

        mode = self.mode_var.get()
        threading.Thread(
            target=self._download_spotify if source == "spotify" else self._download,
            args=(url, str(out), mode), daemon=True
        ).start()

    def _download(self, url: str, out_dir: str, mode: str):
        try:
            opts = download_options(out_dir, mode)
            opts["progress_hooks"] = [self._hook_video if mode == "video" else self._hook_audio]
            opts["postprocessor_hooks"] = [lambda d: self._pp_hook(d, mode)]
            with YoutubeDL(opts) as ydl:
                ydl.download([url])
            self._q.put(("done", out_dir))
        except Exception as e:
            self._q.put(("error", str(e)))

    def _download_spotify(self, url: str, out_dir: str, _mode: str):
        client = None
        try:
            from spotdl.download.downloader import Downloader
            from spotdl.utils.config import SPOTIFY_OPTIONS
            from spotdl.utils.search import get_simple_songs
            from spotdl.utils.spotify import SpotifyClient, SpotifyError

            options = download_options(out_dir, "audio")
            self._q.put(("progress", (0.0, "Reading Spotify track list…")))
            try:
                SpotifyClient()
            except SpotifyError:
                SpotifyClient.init(
                    client_id=SPOTIFY_OPTIONS["client_id"],
                    client_secret=SPOTIFY_OPTIONS["client_secret"],
                    headless=True,
                )
            client = Downloader(settings={
                    "format": "mp3",
                    "output": str(Path(out_dir) / "{artists} - {title} [{track-id}].{output-ext}"),
                    "ffmpeg": find_tool("ffmpeg"),
                    "audio_providers": ["youtube-music", "youtube"],
                    "lyrics_providers": [],
                    "threads": 1,
                    "simple_tui": True,
                    "overwrite": "skip",
                })
            # Pass native options so paths with spaces work on every platform.
            for provider in client.audio_providers:
                provider.audio_handler.params.update({
                    key: options[key] for key in ("js_runtimes", "ffmpeg_location", "socket_timeout")
                })
            # Fetch the list first; Downloader fills in metadata for each song
            # as it is downloaded, rather than blocking on the entire playlist.
            songs = get_simple_songs([url])
            if not songs:
                raise RuntimeError("No tracks found. Check that this Spotify link is public and available.")
            failed = []
            for index, song in enumerate(songs):
                self._q.put(("progress", (index / len(songs) * 100,
                    f"Track {index + 1}/{len(songs)}: {song.display_name}")))
                try:
                    _, path = client.download_song(song)
                    if path is None:
                        failed.append(song.display_name)
                except Exception:
                    failed.append(song.display_name)
            if failed:
                self._q.put(("partial", f"Saved {len(songs) - len(failed)}/{len(songs)} tracks to {out_dir}. "
                             "Some tracks could not be matched or downloaded:\n" + "\n".join(failed)))
            else:
                self._q.put(("done", f"{out_dir} ({len(songs)} tracks)"))
        except Exception as e:
            self._q.put(("error", f"Spotify download failed: {e}"))
        finally:
            if client is not None:
                client.progress_handler.close()
                client.loop.close()

    def _hook_audio(self, d):
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            pct = (done / total * 100) if total else 0
            title = d.get("info_dict", {}).get("title", "")
            self._q.put(("progress", (pct, f"Downloading: {title}")))
        elif status == "finished":
            self._q.put(("progress", (100.0, "Converting to MP3…")))

    def _hook_video(self, d):
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            pct = (done / total * 100) if total else 0
            title = d.get("info_dict", {}).get("title", "")
            self._q.put(("progress", (pct, f"Downloading: {title}")))
        elif status == "finished":
            self._q.put(("progress", (100.0, "Merging video + audio…")))

    def _pp_hook(self, d, mode="audio"):
        if d.get("status") == "started":
            self._q.put(("progress", (100.0, "Preparing MP4…" if mode == "video" else "Converting to MP3…")))

    def _drain_queue(self):
        try:
            while True:
                kind, payload = self._q.get_nowait()
                if kind == "progress":
                    pct, msg = payload
                    self.progress_var.set(pct)
                    self.status_var.set(msg)
                    self._status_base = msg
                    self._status_at = time.monotonic()
                elif kind == "done":
                    self.progress_var.set(100.0)
                    self.status_var.set(f"Done. Saved to {payload}")
                    self.btn.config(state="normal")
                    self._busy = False
                elif kind in ("error", "partial"):
                    self.progress_var.set(0.0)
                    self.status_var.set(payload.splitlines()[0])
                    self.btn.config(state="normal")
                    self._busy = False
                    if kind == "partial":
                        messagebox.showwarning("Spotify download results", payload)
                    else:
                        messagebox.showerror("Download failed", payload)
        except queue.Empty:
            pass
        if self._busy:
            elapsed = int(time.monotonic() - self._status_at)
            if elapsed >= 5:
                self.status_var.set(f"{self._status_base} ({elapsed}s elapsed)")
        self.after(100, self._drain_queue)


if __name__ == "__main__":
    # Windowed Python / packaged builds have no console streams.
    if sys.stdout is None or sys.stderr is None:
        log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BoisClubDownloader"
        log_dir.mkdir(parents=True, exist_ok=True)
        log = (log_dir / "app.log").open("a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    parser = argparse.ArgumentParser(description="Bois Club YouTube and Spotify downloader")
    parser.add_argument("url", nargs="?")
    parser.add_argument("--output", help="Download folder")
    parser.add_argument("--download", action="store_true", help="Start downloading on launch")
    args = parser.parse_args()
    app = App()
    if args.output:
        app.out_dir.set(args.output)
    if args.url:
        app.url_var.set(args.url)
        if spotify_url(args.url):
            app.source_var.set("spotify")
            app._update_source()
        if args.download:
            app.after(300, app._start)
    app.mainloop()
