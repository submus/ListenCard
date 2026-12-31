import contextlib
import io
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from listencard.app import App
from listencard.artwork import Artwork, ArtworkFinder, user_region
from listencard.config import Config
from listencard.discord import (BadClientID, DiscordStatus,
                                         DiscordUnavailable)
from listencard.sources import SourceError
from listencard.spotify import SpotifyFinder
from listencard.track import Track
from listencard.web import Web

SONG = Track("playing", "Fine China", "Future & Juice WRLD", "WRLD ON DRUGS", 141.0, 10.0)


class FakeDiscord:
    """Speaks Discord's local protocol and records each activity."""

    def __init__(self, folder, hello=None):
        self.activities = []
        self.hello = hello or {"cmd": "DISPATCH", "evt": "READY", "data": {}}
        self.clients = []
        self._open(folder)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        with contextlib.suppress(OSError):
            while True:
                client = self._next_client()
                self.clients.append(client)
                threading.Thread(target=self._talk, args=(client,), daemon=True).start()

    def _talk(self, client):
        with contextlib.suppress(OSError, EOFError, struct.error):
            while True:
                op, message = self._receive(client)
                reply = self.hello
                if op == 1:
                    self.activities.append(message["args"].get("activity"))
                    reply = {"cmd": "SET_ACTIVITY", "evt": None, "data": {}}
                data = json.dumps(reply).encode()
                self._send(client, struct.pack("<II", 1, len(data)) + data)


class SocketDiscord(FakeDiscord):
    """Mac and Linux: a socket file."""

    def _open(self, folder):
        self.path = os.path.join(folder, "discord-ipc-0")
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(self.path)
        self.server.listen()

    def _next_client(self):
        return self.server.accept()[0]

    def _receive(self, client):
        op, size = struct.unpack("<II", client.recv(8))
        return op, json.loads(client.recv(size))

    def _send(self, client, data):
        client.sendall(data)

    def stop(self):
        self.server.close()
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self.path)
        for client in self.clients:
            with contextlib.suppress(OSError):
                client.shutdown(socket.SHUT_RDWR)
            client.close()


class PipeDiscord(FakeDiscord):
    """Windows: a named pipe, with a few copies waiting for clients like the real one."""

    PIPE = r"\\.\pipe\discord-ipc-0"

    def _open(self, folder):
        self.stopped = threading.Event()
        self.waiting = threading.Barrier(5)
        self.threads = [threading.Thread(target=self._serve, daemon=True) for _ in range(4)]
        for thread in self.threads:
            thread.start()
        self.waiting.wait(5)

    def _accept(self):
        pass  # each thread below takes its own clients

    def _serve(self):
        import _winapi
        from multiprocessing.connection import PipeConnection

        first = True
        while not self.stopped.is_set():
            handle = _winapi.CreateNamedPipe(
                self.PIPE, _winapi.PIPE_ACCESS_DUPLEX | _winapi.FILE_FLAG_OVERLAPPED,
                _winapi.PIPE_TYPE_MESSAGE | _winapi.PIPE_READMODE_MESSAGE | _winapi.PIPE_WAIT,
                _winapi.PIPE_UNLIMITED_INSTANCES, 8192, 8192, 0, _winapi.NULL)
            if first:
                self.waiting.wait(5)
                first = False
            with PipeConnection(handle) as client, contextlib.suppress(OSError):
                connecting = _winapi.ConnectNamedPipe(handle, overlapped=True)
                while _winapi.WaitForSingleObject(connecting.event, 50):
                    if self.stopped.is_set():
                        connecting.cancel()
                        break
                else:
                    self._talk(client)

    def _receive(self, client):
        while not client.poll(0.05):
            if self.stopped.is_set():
                raise EOFError
        data = client.recv_bytes()
        return struct.unpack("<I", data[:4])[0], json.loads(data[8:])

    def _send(self, client, data):
        client.send_bytes(data)

    def stop(self):
        self.stopped.set()
        for thread in self.threads:
            thread.join(5)


class DiscordStatusTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        patch = mock.patch.dict(os.environ, XDG_RUNTIME_DIR=self.folder)
        patch.start()
        self.addCleanup(patch.stop)

    def start(self, **options):
        kind = PipeDiscord if sys.platform == "win32" else SocketDiscord
        fake = kind(self.folder, **options)
        self.addCleanup(fake.stop)
        return fake

    def test_shows_and_clears_a_song(self):
        fake, status = self.start(), DiscordStatus("1" * 18)
        status.show(SONG, Artwork("https://img", "https://song"))
        status.clear()
        status.close()
        sent = fake.activities[0]
        self.assertEqual(sent["type"], 2)
        self.assertEqual(sent["status_display_type"], 2)
        self.assertEqual((sent["details"], sent["state"]), (SONG.title, SONG.artist))
        self.assertEqual(sent["assets"]["large_image"], "https://img")
        times = sent["timestamps"]
        self.assertEqual(times["end"] - times["start"], 141)
        self.assertAlmostEqual(times["start"], time.time() - 10, delta=3)
        self.assertIsNone(fake.activities[1])

    def test_card_has_links_buttons_and_icon(self):
        fake, status = self.start(), DiscordStatus("1" * 18)
        status.show(SONG, Artwork("https://img", "https://song", "https://artist",
                                  "https://album"))
        status.show(SONG, Artwork())
        status.close()
        full, bare = fake.activities
        self.assertEqual((full["details_url"], full["state_url"]),
                         ("https://song", "https://artist"))
        self.assertEqual(full["assets"], {
            "large_image": "https://img", "large_text": SONG.album,
            "large_url": "https://album"})
        self.assertEqual(full["name"], "Music")
        self.assertEqual(full["buttons"], [
            {"label": "Play on Apple Music", "url": "https://song"},
            {"label": "Find on Spotify", "url": "https://open.spotify.com/search/"
                                                "Fine%20China%20Future%20%26%20Juice%20WRLD"}])
        # Nothing found: the icon takes the place of the art.
        self.assertEqual(bare["assets"], {"large_image": DiscordStatus.ICON,
                                          "large_text": SONG.album})
        self.assertEqual([b["label"] for b in bare["buttons"]], ["Find on Spotify"])

    def test_leaves_out_links_that_are_too_long(self):
        self.assertIsNone(DiscordStatus._link("https://" + "a" * 256))
        song = Track("playing", "歌" * 100, "Someone")
        self.assertIsNone(DiscordStatus._buttons(song, Artwork()))

    def test_reconnects_after_discord_restarts(self):
        status = DiscordStatus("1" * 18)
        with self.assertRaises(DiscordUnavailable):
            status.show(SONG, Artwork())
        first = self.start()
        status.show(SONG, Artwork())
        first.stop()
        with self.assertRaises(DiscordUnavailable):
            status.show(SONG, Artwork())
        second = self.start()
        status.show(SONG, Artwork())
        status.close()
        self.assertEqual(len(second.activities), 1)

    def test_wrong_application_id(self):
        self.start(hello={"code": 4000, "message": "Invalid Client ID"})
        with self.assertRaises(BadClientID):
            DiscordStatus("1" * 18).show(SONG, Artwork())

    def test_text_fits_discord_limits(self):
        self.assertEqual(len(DiscordStatus._fit("X")), 2)
        self.assertEqual(len(DiscordStatus._fit("a" * 300)), 128)
        self.assertIsNone(DiscordStatus._fit(""))


class AppTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.discord, self.player = mock.Mock(), mock.Mock()
        artwork = mock.Mock()
        self.app = App(self.discord, self.player, artwork, clock=lambda: self.now)
        self.play(SONG)

    def play(self, track):
        self.player.read.side_effect = None
        self.player.read.return_value = track

    def tick(self, seconds=0.0):
        self.now += seconds
        with contextlib.redirect_stdout(io.StringIO()):
            self.app.on_tick()

    def at(self, position):
        return Track("playing", SONG.title, SONG.artist, SONG.album, 141.0, position)

    def test_same_song_is_sent_once(self):
        self.tick()
        self.play(self.at(15.0))
        self.tick(5)
        self.assertEqual(self.discord.show.call_count, 1)

    def test_slow_art_search_keeps_the_position_right(self):
        def slow(track):
            self.now += 4
            return Artwork()
        self.app._artwork.find.side_effect = slow
        self.tick()
        self.assertEqual(self.discord.show.call_args[0][0].position, 14.0)

    def test_turning_sharing_off_during_the_search_sends_nothing(self):
        def search(track):
            self.app.sharing = False
            return Artwork()
        self.app._artwork.find.side_effect = search
        self.tick()
        self.discord.show.assert_not_called()

    def test_seeking_sends_again(self):
        self.tick()
        self.play(self.at(90.0))
        self.tick(5)
        self.assertEqual(self.discord.show.call_count, 2)

    def test_unchanged_song_is_refreshed(self):
        self.tick()
        self.play(self.at(45.0))
        self.tick(35)
        self.assertEqual(self.discord.show.call_count, 2)

    def test_pause_clears_once(self):
        self.tick()
        self.play(Track("paused", SONG.title))
        self.tick(5)
        self.tick(5)
        self.discord.clear.assert_called_once()

    def test_fast_skips_are_spaced_out(self):
        self.tick()
        self.play(Track("playing", "Next", "A", "B", 100.0, 0.0))
        self.app.on_change(Track("playing", "Next"))
        self.tick(1)
        self.assertEqual(self.discord.show.call_count, 1)
        self.tick(3)
        self.assertEqual(self.discord.show.call_args[0][0].title, "Next")

    def test_uses_notification_when_applescript_fails(self):
        self.player.read.side_effect = SourceError("broken")
        self.app.on_change(Track("playing", "Stream", "A"))
        self.tick()
        self.assertEqual(self.discord.show.call_args[0][0].title, "Stream")

    def test_retries_when_discord_is_closed(self):
        self.discord.show.side_effect = [DiscordUnavailable(), None]
        self.tick()
        self.tick(5)
        self.assertEqual(self.discord.show.call_count, 2)


class SpotifyTests(unittest.TestCase):
    RIGHT, WRONG = "a" * 22, "b" * 22

    def find(self, *replies):
        finder = SpotifyFinder(None, ArtworkFinder._plain)
        with mock.patch.object(finder, "_get", side_effect=replies):
            return finder.find(SONG)

    def test_skips_another_version(self):
        ids = [{"spotify_track_ids": [self.WRONG, "not an id", self.RIGHT]}]
        self.assertEqual(self.find(ids, {"title": "Fine China (Remix)"}, {"title": "Fine China"}),
                         f"https://open.spotify.com/track/{self.RIGHT}")

    def test_no_link_when_not_found_or_offline(self):
        self.assertIsNone(self.find([{"spotify_track_ids": []}]))
        self.assertIsNone(self.find(OSError("offline")))
        self.assertIsNone(self.find([{"spotify_track_ids": [self.WRONG]}], {"title": "Other"}))

    def test_button_says_play_only_with_the_exact_song(self):
        def button(artwork):
            return DiscordStatus._buttons(SONG, artwork)[-1]
        self.assertEqual(button(Artwork(spotify_link="https://s")),
                         {"label": "Play on Spotify", "url": "https://s"})
        self.assertEqual(button(Artwork())["label"], "Find on Spotify")


class ArtworkTests(unittest.TestCase):
    RESULTS = [
        {"trackName": "Fine China (Remix)", "artistName": "Future", "artworkUrl100": "no"},
        {"trackName": "Fine China", "artistName": "Chris Brown", "artworkUrl100": "no"},
        {"trackName": "Fine China", "artistName": "Juice WRLD", "collectionName": "Hits",
         "artworkUrl100": "https://a/100x100bb.jpg"},
        {"trackName": "Fine China", "artistName": "Future & Juice WRLD",
         "collectionName": "WRLD ON DRUGS", "artworkUrl100": "https://b/100x100bb.jpg",
         "trackViewUrl": "https://album?i=1", "artistViewUrl": "https://artist",
         "collectionViewUrl": "https://album?i=1"},
    ]

    def test_prefers_the_same_album(self):
        self.assertEqual(ArtworkFinder.choose(SONG, self.RESULTS),
                         Artwork("https://b/1024x1024bb.jpg", "https://album?i=1",
                                 "https://artist", "https://album"))

    def test_ignores_guests_and_ep_in_names(self):
        song = Track("playing", "HAPPY (feat. chelmico)", "AAAMYYY", "THANKS EP - EP")
        listed = {"trackName": "HAPPY", "artistName": "AAAMYYY", "artworkUrl100": "art"}
        self.assertEqual(ArtworkFinder.choose(song, [listed]).image, "art")
        remix = dict(listed, trackName="HAPPY (Remix)")
        self.assertIsNone(ArtworkFinder.choose(song, [remix]).image)

    def test_tries_other_stores_then_the_album(self):
        song = Track("playing", "HAPPY (feat. chelmico)", "AAAMYYY", "THANKS EP - EP")
        album = {"artistName": "AAAMYYY", "collectionName": "THANKS EP - EP",
                 "artworkUrl100": "art", "collectionViewUrl": "link"}
        finder = ArtworkFinder("us")
        finder._spotify = mock.Mock(**{"find.return_value": None})
        with mock.patch.object(finder, "_search", side_effect=[[], [], [], [album]]) as search:
            self.assertEqual(finder.find(song), Artwork("art", "link", None, "link"))
            finder.find(song)
        self.assertEqual([call.args for call in search.call_args_list], [
            ("HAPPY AAAMYYY", "song", "US"), ("HAPPY AAAMYYY", "song", "JP"),
            ("THANKS EP AAAMYYY", "album", "US"), ("THANKS EP AAAMYYY", "album", "JP")])

    @unittest.skipUnless(sys.platform in ("darwin", "win32"), "needs a Mac or Windows")
    def test_reads_the_region(self):
        self.assertRegex(user_region() or "US", "^[A-Za-z]{2}$")

    def test_no_match_gives_no_art(self):
        self.assertEqual(ArtworkFinder.choose(SONG, self.RESULTS[:2]), Artwork())

    def test_network_failure_gives_no_art(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            self.assertEqual(ArtworkFinder().find(SONG), Artwork())


class WebTests(unittest.TestCase):
    def reply(self, url="https://b", data=b"ok"):
        reply = mock.MagicMock(url=url)
        reply.__enter__.return_value = reply
        reply.read.side_effect = io.BytesIO(data).read
        return mock.patch("urllib.request.urlopen", return_value=reply)

    def test_reads_only_https(self):
        with self.reply() as urlopen:
            self.assertEqual(Web().get("https://a", 1), b"ok")
            for url in ("http://a", "file:///etc/hosts"):
                with self.assertRaises(ValueError):
                    Web().get(url, 1)
        self.assertEqual(urlopen.call_count, 1)

    def test_refuses_a_redirect_to_http_and_a_huge_reply(self):
        for reply in (self.reply(url="http://b"), self.reply(data=b"x" * 11)):
            with reply, mock.patch.object(Web, "MAX_BYTES", 10):
                with self.assertRaises(ValueError):
                    Web().get("https://a", 1)


class ConfigTests(unittest.TestCase):
    def test_remembers_that_sharing_is_off(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a/client_id"
            self.assertTrue(Config(path).sharing)
            Config(path).sharing = False
            self.assertFalse(Config(path).sharing)
            Config(path).sharing = True
            self.assertTrue(Config(path).sharing)

    def test_remembers_the_id(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Config(Path(folder) / "a/client_id")
            self.assertEqual(config.load(), Config.DEFAULT_ID)
            config.save("1" * 18)
            self.assertEqual(config.load(), "1" * 18)
        self.assertFalse(config.is_valid("abc"))


if __name__ == "__main__":
    unittest.main()
