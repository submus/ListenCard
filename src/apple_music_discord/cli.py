from __future__ import annotations

import argparse
import platform
import sys

from .config import Config

HELP_ID = """You need a Discord Application ID. This is a one-time step:
  1. Open https://discord.com/developers/applications
  2. Press New Application and name it "Apple Music" (the name shows in your status)
  3. Copy the Application ID from the General Information page
"""


def get_client_id(config: Config, given: str | None) -> str:
    saved = None if given else config.load()
    if saved:
        return saved
    if given is None:
        print(HELP_ID)
        given = input("Paste the Application ID: ")
    client_id = given.strip()
    if not config.is_valid(client_id):
        sys.exit("That is not an Application ID. It should be 17 to 20 digits.")
    config.save(client_id)
    return client_id


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="apple-music-discord",
        description="Show your Apple Music song as your Discord status.")
    parser.add_argument("--client-id", help="set or change the Discord Application ID")
    parser.add_argument("--check", action="store_true",
                        help="only print what Music reports, without using Discord")
    parser.add_argument("--login", choices=["on", "off"],
                        help="start in the background now and at every login, or stop that")
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("apple-music-discord only works on a Mac.")

    from .app import App
    from .artwork import ArtworkFinder, mac_region
    from .discord import BadClientID, DiscordStatus
    from .lock import SingleInstance
    from .login import LoginError, LoginItem
    from .monitor import Monitor

    try:
        if args.check:
            print("macOS", platform.mac_ver()[0], "| Python", platform.python_version())
            Monitor().run()
        elif args.login == "off":
            LoginItem().turn_off()
            print("Stopped. It will no longer start at login.")
        elif args.login == "on":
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
                sys.exit("Already running. To stop the background copy, use --login off.")
            print("Running. Press Ctrl+C to stop.", flush=True)
            App(DiscordStatus(client_id), artwork=ArtworkFinder(mac_region())).run()
    except BadClientID as error:
        sys.exit(f"{error} Set the right one with --client-id.")
    except LoginError as error:
        sys.exit(str(error))
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
