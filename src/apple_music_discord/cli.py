import platform
import sys

from .monitor import Monitor


def main() -> None:
    if sys.platform != "darwin":
        sys.exit("apple-music-discord only works on a Mac.")
    print("macOS", platform.mac_ver()[0], "| Python", platform.python_version())
    try:
        Monitor().run()
    except KeyboardInterrupt:
        print("\nStopped.")
