from __future__ import annotations

import argparse
import platform
import sys

from .config import Config


def get_client_id(config: Config, given: str | None) -> str:
    if given is None:
        return config.load()
    client_id = given.strip()
    if not config.is_valid(client_id):
        sys.exit("That is not an Application ID. It should be 17 to 20 digits.")
    config.save(client_id)
    return client_id


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="apple-music-discord",
        description="Show your Apple Music song as your Discord status.")
    parser.add_argument("--client-id", help="use your own Discord Application ID")
    parser.add_argument("--check", action="store_true",
                        help="only print what Music reports, without using Discord")
    parser.add_argument("--login", choices=["on", "off"],
                        help="start in the background now and at every login, or stop that")
    args = parser.parse_args()
    if sys.platform not in ("darwin", "win32"):
        sys.exit("apple-music-discord only works on a Mac or on Windows.")
    if args.login and sys.platform != "darwin":
        sys.exit("--login is only for a Mac. On Windows, use the tray app.")

    from .app import App
    from .artwork import ArtworkFinder, user_region
    from .discord import BadClientID, DiscordStatus
    from .lock import SingleInstance
    from .login import LoginError
    from .monitor import Monitor

    try:
        if args.check:
            print(platform.platform(), "| Python", platform.python_version())
            Monitor().run()
        elif args.login == "off":
            from .login import LoginItem
            LoginItem().turn_off()
            print("Stopped. It will no longer start at login.")
        elif args.login == "on":
            from .login import LoginItem
            get_client_id(Config(), args.client_id)
            item = LoginItem()
            item.turn_on()
            print("Running in the background, and it will start at every login.")
            print("If macOS asks to let Python control Music, allow it.")
            print(f"Messages go to {item.log}")
        else:
            client_id = get_client_id(Config(), args.client_id)
            lock = SingleInstance()
            if not lock.acquire():
                sys.exit("Already running. Quit the app from its icon, or use --login off.")
            print("Running. Press Ctrl+C to stop.", flush=True)
            App(DiscordStatus(client_id), artwork=ArtworkFinder(user_region())).run()
    except BadClientID as error:
        sys.exit(f"{error} Set the right one with --client-id.")
    except LoginError as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        print("\nStopped.")
