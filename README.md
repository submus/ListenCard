# apple-music-discord

A small macOS command that will show your current Apple Music song as your
Discord status, the way Spotify's status works.

**Status:** it reads the song and prints it. Sending it to Discord comes next.

## Run it

```
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/apple-music-discord
```

If macOS asks to let Terminal control Music, allow it. Play, skip and pause some
songs, then press Ctrl+C to stop.

## How the code is split

| File | Job |
| --- | --- |
| `track.py` | `Track`: one song and whether it is playing |
| `sources/applescript.py` | `AppleScriptSource`: asks Music for the current song |
| `sources/notifications.py` | `NotificationSource`: hears when Music changes song |
| `monitor.py` | `Monitor`: prints what each source reports |
| `cli.py` | Starts the command |

There are two sources because AppleScript is reported to fail on macOS 26 for
streamed songs that are not in your library. The monitor prints both so they can
be compared.

## Tests

```
PYTHONPATH=src python3 -m unittest discover tests
```
