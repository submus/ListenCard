# Apple Music Discord

A small Mac and Windows app that shows your current Apple Music song as your
Discord status, with the artist, album art and a progress bar.

It is not made by Apple or Discord.

## Use the app

1. Download the file for your computer: `Mac-Apple-silicon`, `Mac-Intel` or `Windows`.
2. Open it. On a Mac, unzip it and move the app to your Applications folder first.
3. Play a song in the Apple Music app, with the Discord desktop app open and
   activity sharing turned on in Discord's settings.

A small window shows the current song and whether it is on your Discord profile.
There you can also turn sharing off, or make the app start at login. Closing the
window does not stop the app. It keeps running behind the purple note icon in the
menu bar on a Mac, or near the clock on Windows. Use that icon to open the window
again or to quit.

**The first time you open it, your computer will warn you**, because the app is
not signed with a paid developer certificate:

- **Mac:** close the warning, then go to System Settings > Privacy & Security and
  press Open Anyway. After that, allow the app to control Music.
- **Windows:** press More info, then Run anyway.

It only sees songs playing in the Apple Music app on the same computer, not on
your phone.

On the card, the title, artist and album art open Apple Music. Other people also see
two buttons, Play on Apple Music and Find on Spotify. Discord does not show you the
buttons on your own card, so ask a friend to check them.

To find album art and links, the app sends the song title, artist and album to Apple's
public iTunes search. It tries your computer's region first, then the US and Japan.

## Use the terminal command instead

```
python3 -m venv ~/.apple-music-discord
~/.apple-music-discord/bin/pip install .
~/.apple-music-discord/bin/apple-music-discord
```

Press Ctrl+C to stop, which also removes the status.

| Option | What it does |
| --- | --- |
| `--client-id ID` | Use your own Discord Application ID |
| `--check` | Only print what the music app reports, without using Discord |
| `--login on` / `--login off` | Mac only: run in the background and at every login, or stop that |

With `--login on`, messages go to `~/Library/Logs/apple-music-discord.log`. Use
either this or the app, because only one copy runs at a time.

## How the code is split

| File | Job |
| --- | --- |
| `track.py` | `Track`: one song and whether it is playing |
| `sources/applescript.py` | `AppleScriptSource`: asks Music on a Mac for the current song |
| `sources/windows.py` | `WindowsMediaSource`: asks Windows what Apple Music is playing |
| `sources/notifications.py` | `NotificationSource`: hears when Music on a Mac changes song |
| `artwork.py` | `ArtworkFinder`: finds album art and links |
| `discord.py` | `DiscordStatus`: sets and clears the status |
| `app.py` | `App`: keeps Discord the same as Music |
| `config.py` | `Config`: remembers the Application ID |
| `status.py` | `Status`: what the app is doing now |
| `tray.py` | `TrayApp`: the icon and its menu, and `Worker`: runs `App` in the background |
| `window.py` | `StatusWindow`: the small window |
| `icon.py` | Draws the icon |
| `autostart.py` | Starts the app at login, on Mac and Windows |
| `login.py` | `LoginItem`: the `--login` option of the command |
| `lock.py` | `SingleInstance`: stops two copies running at once |
| `monitor.py` | `Monitor`: prints what each source reports, for `--check` |
| `cli.py` | Reads the options and starts the app |

## Tests and builds

```
python3 -m venv .venv
.venv/bin/pip install ".[app]" pyinstaller
.venv/bin/python -m unittest discover tests
.venv/bin/python -m apple_music_discord.tray     # run the app from source
.venv/bin/pyinstaller packaging/app.spec         # build it into dist/
```

GitHub builds the app for every pull request. To make a release, change the version in
`pyproject.toml` and update `packaging/release-notes.md`. Once that is on main, GitHub
makes a draft release with the downloads. Only you can see it until you publish it.
