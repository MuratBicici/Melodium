# Melodium

What is playing, from any app that tells Windows about it (Spotify, a browser, a player). Part of the ium family; runs on its
own or inside Corium, where its waves sit on either side of the bar's clock.

- **The song**: its cover, name and artist. The window takes its colours from the cover, and the theme's when there is none.
- **The sound's bars**: 32 bars that move with what the speakers play, read only while the window is open and something plays.
  The sound is never recorded or kept: a few hundred samples at a time are turned into bars and dropped.
- **A wave that is also the position**: click or drag it to go to another part of the song, when the app allows it.
- **Previous, play or pause, next**; Space, Left and Right do the same while the window is open.
- **The apps** that play: when more than one does, pick the one the window shows and steers.
- **The main volume** and mute. Fuller sound settings belong to Sonium.
- **On the bar** (inside Corium): two small waves beside the clock while sound plays, the spectrum in ten bands with the bass next
  to the clock. The spectrum is made 30 times a second while they show and stops after three quiet seconds. A click opens
  Melodium in the middle at the top, a right click plays or pauses. Settings › "Waves on the bar while sound plays" turns them off.

Lyrics are left to Groovium.

Open it with Ctrl+Alt+P, from its tray icon, or with `melodium --show`. With Questium in the same Corium, "oynat", "duraklat",
"sonraki", "önceki" (play, pause, next, previous) steer what Melodium shows.

## Installing it

Windows 10 (1809) or later, 64-bit. With [Corium](https://github.com/MuratBicici/Corium), add Melodium from Corium's list; that is the smallest download.
On its own: download `Melodium-<version>-setup.exe` from the latest release and open it; no administrator rights are needed.
The files are not signed, so Windows may say that it does not know the publisher. The portable zip runs from any folder and keeps its data there.

## Settings and updates

The waves on the bar, and how far one turn of the wheel goes. Alone, the settings also hold the shortcut, the language, the look of the ium family (dark or light, the wallpaper's colours or your
own) and the updates; inside Corium those last two are in Corium's settings.

An installed Melodium looks once a day on GitHub for a new version and changes over while its window is closed. The settings can turn that into a question, or off.
It is a plain download: nothing about you or your computer is sent. Run from source, it looks for nothing.

## Development

    py -3.12 -m venv .venv
    .venv\Scripts\pip install -e ..\iumkit -e .[dev]
    .venv\Scripts\python -m melodium --show
    .venv\Scripts\python -m pytest -q
    .venv\Scripts\pyinstaller --noconfirm packaging\melodium.spec

The tests use made-up media sessions and speakers: they read nothing and steer nothing. `tools/make_icon.py` draws the icon.

MIT licence. See THIRD_PARTY.md for the software in the released files and the methods adapted from YASB.
