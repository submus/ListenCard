<h1>🎧 ListenCard</h1>

<p>
  <b>for Apple Music</b>
</p>

<p>
  Show what you're playing in Apple Music, right on your Discord profile.<br>
  For Mac and Windows.
</p>

<p>
  <a href="https://github.com/submus/listencard/releases/latest"><b>Download the app</b></a>
</p>

<p>
  <img src="docs/window.png" width="380" alt="The app window with a song, its progress and two settings">
</p>

Discord does this for Spotify, but not for Apple Music. This little app fills the gap:

- Your song, artist, album art and a progress bar on your Discord profile
- Buttons that let friends open the song in Apple Music or Spotify
- One click to stop sharing whenever you like
- Starts by itself at login, if you want it to

### Website

https://submus.github.io/ListenCard/

## Get started

You need the **Apple Music app** and the **Discord desktop app** on the same computer.

### On a Mac

1. [Download](https://github.com/submus/listencard/releases/latest) the
   **Mac-Apple-silicon** file for an M1 or newer, or **Mac-Intel** for an older Mac.
2. Unzip it, move the app to your Applications folder and open it.
3. Your Mac will block it the first time. Go to **System Settings > Privacy & Security**
   and press **Open Anyway**.
4. Allow the app to control Music when it asks. That's how it reads your song.

### On Windows

1. [Download](https://github.com/submus/listencard/releases/latest) the
   **Windows** file and open it.
2. If Windows shows a warning, press **More info**, then **Run anyway**.

The Windows version is new and hasn't been tested with real music yet, so please say
if something doesn't work.

### Then play a song 🎧

That's it! Your song should show on your Discord profile within a few seconds. You can
close the window, and the app keeps running behind the purple headphones icon in your menu bar,
or near the clock on Windows. Use that icon to open the window again or to quit.

<details>
  <summary><h2>Questions</h2></summary>

**Why does my computer warn me about the app?**
Apple and Microsoft show a warning for apps without a paid developer certificate, and
this free app doesn't have one. All the code is here if you want to look first.

**My song doesn't show on Discord. What can I check?**
Make sure the Discord desktop app is open, not only the website, and that activity
sharing is turned on in Discord's settings. The app's window tells you what it is waiting for.

**Does it work when I play music on my phone?**
No, it only sees songs playing on your computer. Friends can still see your song from
Discord on their phones.

**I don't see the buttons on my own profile.**
Discord hides them from you. Your friends can see them.

**What does the app send, and where?**
Your song goes to Discord. To find the album art and links, the app also sends the song
title, artist and album to Apple's public iTunes search and to ListenBrainz, a free music
database. It then checks the Spotify link with Spotify. No account is used for any of this.
</details>

## TODO

- [ ] Install with Homebrew on a Mac (`brew install`)

## For developers

<details>
<summary>Use the terminal command instead of the app</summary>

```
python3 -m venv ~/.listencard
~/.listencard/bin/pip install .
~/.listencard/bin/listencard
```

Press Ctrl+C to stop, which also removes the status.

| Option | What it does |
| --- | --- |
| `--client-id ID` | Use your own Discord Application ID |
| `--check` | Only print what the music app reports, without using Discord |
| `--login on` / `--login off` | Mac only: run in the background and at every login, or stop that |

With `--login on`, messages go to `~/Library/Logs/listencard.log`. Use
either this or the app, because only one copy runs at a time.

</details>

<details>
<summary>How the code is split, tests and builds</summary>

### How the code is split

| File | Job |
| --- | --- |
| `track.py` | `Track`: one song and whether it is playing |
| `sources/applescript.py` | `AppleScriptSource`: asks Music on a Mac for the current song |
| `sources/windows.py` | `WindowsMediaSource`: asks Windows what Apple Music is playing |
| `sources/notifications.py` | `NotificationSource`: hears when Music on a Mac changes song |
| `artwork.py` | `ArtworkFinder`: finds album art and links |
| `spotify.py` | `SpotifyFinder`: finds the same song on Spotify |
| `discord.py` | `DiscordStatus`: sets and clears the status |
| `app.py` | `App`: keeps Discord the same as Music |
| `web.py` | `Web`: reads from the web, only over HTTPS |
| `config.py` | `Config`: remembers the Application ID and if sharing is off |
| `status.py` | `Status`: what the app is doing now |
| `tray.py` | `TrayApp`: the icon and its menu, and `Worker`: runs `App` in the background |
| `window.py` | `StatusWindow`: the small window |
| `icon.py` | Draws the icon |
| `autostart.py` | Starts the app at login, on Mac and Windows |
| `login.py` | `LoginItem`: the `--login` option of the command |
| `lock.py` | `SingleInstance`: stops two copies running at once |
| `monitor.py` | `Monitor`: prints what each source reports, for `--check` |
| `cli.py` | Reads the options and starts the app |

### Tests and builds

```
python3.13 -m venv .venv
.venv/bin/pip install --require-hashes -r packaging/requirements.txt
.venv/bin/pip install --no-deps .
.venv/bin/python -m unittest discover tests
.venv/bin/python -m listencard.tray     # run the app from source
.venv/bin/pyinstaller packaging/app.spec         # build it into dist/
```

GitHub builds the app for every pull request. The app is built with the exact
versions in `packaging/requirements.txt`. To make a release, change the version in
`pyproject.toml` and update `packaging/release-notes.md`. Once that is on main, GitHub
makes a draft release with the downloads. Only you can see it until you publish it.

</details>

---

This is a fan project. It is not made by or connected to Apple, Discord or Spotify.

The code is free to use and change under the [MIT license](LICENSE).
