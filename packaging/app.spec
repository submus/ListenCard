# PyInstaller settings. Run from the repo folder: pyinstaller packaging/app.spec
import sys
from importlib.metadata import version

from PyInstaller.utils.hooks import collect_submodules

from apple_music_discord.icon import draw_icon

NAME = "Apple Music Discord"
VERSION = version("apple-music-discord")
mac = sys.platform == "darwin"
icon = f"{workpath}/icon.{'icns' if mac else 'ico'}"
draw_icon(1024 if mac else 256).save(icon)

analysis = Analysis(
    ["launch.py"],
    hiddenimports=[] if mac else collect_submodules("winrt"),
)
pyz = PYZ(analysis.pure)

if mac:
    exe = EXE(pyz, analysis.scripts, exclude_binaries=True, name=NAME, console=False)
    BUNDLE(
        COLLECT(exe, analysis.binaries, analysis.datas, name=NAME),
        name=f"{NAME}.app",
        icon=icon,
        version=VERSION,
        bundle_identifier="io.github.submus.apple-music-discord",
        info_plist={
            "LSUIElement": True,  # menu bar only, no Dock icon
            "NSAppleEventsUsageDescription":
                "This lets the app read which song is playing in Music.",
        },
    )
else:
    EXE(pyz, analysis.scripts, analysis.binaries, analysis.datas,
        name=NAME, console=False, icon=icon)
