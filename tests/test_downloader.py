import queue
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import ytmp3


class DownloaderTests(unittest.TestCase):
    def test_spotify_url_accepts_supported_links_only(self):
        for kind in ("track", "playlist", "album"):
            self.assertTrue(ytmp3.spotify_url(f"https://open.spotify.com/{kind}/abc123?si=test"))
        self.assertTrue(ytmp3.spotify_url("https://open.spotify.com/intl-de/track/abc123"))
        for url in ("https://open.spotify.com.evil.test/playlist/abc", "https://open.spotify.com/artist/abc",
                    "https://youtube.com/watch?v=abc", "https://open.spotify.com/playlist/"):
            self.assertFalse(ytmp3.spotify_url(url))

    def test_bundled_tools_take_precedence(self):
        with TemporaryDirectory() as folder:
            executable = Path(folder) / ("ffmpeg.exe" if ytmp3.sys.platform == "win32" else "ffmpeg")
            executable.touch()
            with patch.object(ytmp3.sys, "_MEIPASS", folder, create=True):
                self.assertEqual(ytmp3.find_tool("ffmpeg"), str(executable))

    def test_missing_dependencies_have_actionable_errors(self):
        with patch("ytmp3.find_tool", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "FFmpeg"):
                ytmp3.download_options(".", "audio")
        with patch("ytmp3.find_tool", side_effect=lambda tool: "/bin/" + tool if tool.startswith("ff") else None):
            with self.assertRaisesRegex(RuntimeError, "Node.js"):
                ytmp3.download_options(".", "audio")

    def test_playlist_continues_after_failed_tracks_and_reuses_spotify_client(self):
        harness = SimpleNamespace(_q=queue.Queue())
        songs = [SimpleNamespace(display_name=name) for name in ("First", "Fails", "Last")]
        backend = MagicMock()
        backend.download_song.side_effect = [(songs[0], Path("first.mp3")), RuntimeError("unavailable"),
                                             (songs[2], Path("last.mp3"))]
        with patch("ytmp3.download_options", return_value={"js_runtimes": {}, "ffmpeg_location": ".", "socket_timeout": 30}), \
             patch("spotdl.download.downloader.Downloader", return_value=backend), \
             patch("spotdl.utils.spotify.SpotifyClient") as spotify, \
             patch("spotdl.utils.search.get_simple_songs", return_value=songs):
            ytmp3.App._download_spotify(harness, "https://open.spotify.com/playlist/abc", ".", "audio")
        events = list(harness._q.queue)
        self.assertEqual(backend.download_song.call_count, 3)
        self.assertEqual(events[-1][0], "partial")
        self.assertIn("2/3", events[-1][1])
        self.assertIn("Fails", events[-1][1])
        spotify.init.assert_not_called()
        backend.loop.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
