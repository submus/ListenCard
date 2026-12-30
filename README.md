# apple-music-discord

A small macOS command that shows your current Apple Music song as your Discord
status, with the artist, album art and a progress bar.

## Set up

You need the Discord desktop app, with activity sharing turned on in its settings.

```
python3 -m venv ~/.apple-music-discord
~/.apple-music-discord/bin/pip install .
~/.apple-music-discord/bin/apple-music-discord
```

The first run asks for a Discord Application ID and tells you how to get one. If
macOS asks to let Terminal control Music, allow it. Press Ctrl+C to stop, which
also removes the status.

| Option | What it does |
| --- | --- |
| `--client-id ID` | Set or change the Application ID |
| `--check` | Only print what Music reports, without using Discord |
| `--login on` / `--login off` | Turn starting at login on or off |

To find album art, the tool sends the song title, artist and album to Apple's
public iTunes search. It tries your Mac's region first, then the US and Japan.

## Start at login

```
~/.apple-music-discord/bin/apple-music-discord --login on
```

This also starts it in the background right away. Use `--login off` to stop it.
Its messages go to `~/Library/Logs/apple-music-discord.log`.

## How the code is split

| File | Job |
| --- | --- |
| `track.py` | `Track`: one song and whether it is playing |
| `sources/applescript.py` | `AppleScriptSource`: asks Music for the current song |
| `sources/notifications.py` | `NotificationSource`: hears when Music changes song |
| `artwork.py` | `ArtworkFinder`: finds album art and a song link |
| `discord.py` | `DiscordStatus`: sets and clears the status |
| `app.py` | `App`: keeps Discord the same as Music |
| `config.py` | `Config`: remembers the Application ID |
| `login.py` | `LoginItem`: turns starting at login on and off |
| `lock.py` | `SingleInstance`: stops two copies running at once |
| `monitor.py` | `Monitor`: prints what each source reports, for `--check` |
| `cli.py` | Reads the options and starts the app |

## Tests

```
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/python -m unittest discover tests
```
