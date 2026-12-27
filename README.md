# Burden of Command Access

Burden of Command for blind players, with the screen reader NVDA. Everything is done by key: the story, the menus, the letters and papers and the battlefield are read out in speech and braille.

This is beta 1. It was tested with the help of AI, but there can still be rough edges, and things that do not feel logical. What you think of it is what this beta is for.

Made with the help of an AI assistant. Luke Hughes of Green Tree Games, who makes the game, gave permission for it. Please do not report problems with the mod to him.

## Install

You need Windows, NVDA and the game from Steam. I use [The Full Burden](https://store.steampowered.com/bundle/63993/The_Full_Burden/), a bundle of the game and its extension Three Nations. The game alone is enough.

Download [the installer](https://github.com/aradix85/burden-of-command-access/releases/latest/download/BurdenOfCommandAccessInstaller.exe) and start it. Windows can say that it does not know the program: then choose More info, and Run anyway. It finds the game, and the button Install puts the mod in it.

Then start the game from Steam, as always, or with the button Launch game in the installer. The mod starts with it: the first thing you hear is "Burden of Command is starting, this can take a minute". If you do not hear that, the mod was not loaded. Then start the installer again to see whether there is a newer version, and if there is none, tell me.

Close the game and start the installer again to get a new version, or to remove the mod. Your saved games and your settings always stay. The installer is [Loadstone](https://github.com/bradjrenshaw/loadstone), a mod manager made for screen readers.

## Keys

**F1 tells you at any moment which keys you can use there.** Walk that list with the up and down arrows, and close it with Escape.

Every screen is a list. The arrows walk it, Enter chooses, Escape goes back. Page Up and Page Down turn a page, left and right change a value, and Ctrl stops the speech.

**F4 opens the field manual of the game from anywhere.** It explains the rules, by subject. Its pages are pictures, and the mod reads them for you. Under it stand the letters, papers and photographs with text that you came past since you started the game, to read again. Where the manual names a key, F1 has the last word.

A film speaks for itself, and its subtitles appear on your braille display. Escape skips it.

## A battle in short

You play one platoon at a time: a leader and his men. Each of them can do something as long as he has orders left. Space ends your round, and then the enemy plays one of his.

- Q gives the whole battle. The first line says how it stands, then come the enemies that matter now, your platoons and the objectives.
- Enter on an enemy tells which of your units can fire at him and what to expect of it, who can assault him, and who can move to where he can be fired at. After a shot, Enter brings you back to him, so your next unit can follow up.
- Enter on a platoon and then on a unit selects that unit, and tells all it can do: fire, go somewhere, or carry out an order.
- In every list, right arrow tells more about a line and Escape goes a step back.

Escape also takes back a selection, and when there is nothing left to take back it opens a small menu, where you save, change settings or stop.

If you would rather walk the map itself, you can: the last line of F1 opens the keys for that. In the settings of the game, under GamePlay, you can turn on Hex XY Coordinates: then every place is also told by its column and row.

Begin with the tutorials. They speak of the mouse: where they say left click, choose your unit, and where they say right click, choose where it goes or whom it fires at.

## Problems and ideas

Tell them to me [on GitHub](https://github.com/aradix85/burden-of-command-access/issues): what you did, what you heard and what you expected. If something went wrong, add the two logs from the folder `%LOCALAPPDATA%\boc-access`: `log.txt` is of the last time you played, `log before.txt` of the time before that.

## Build

Pull requests are welcome. You need Python 3.12 or later and the game from Steam. `python tools\fetch_ocria.py` fetches the recogniser that reads the pictures, and `mod\start\start.exe` then starts the game with the mod from the source. After `pip install pytest ruff`, `python -m pytest` and `python -m ruff check .` are the checks, and `python tools\pack.py --without-installer` makes the download.

The source also has a bridge, which is not in the download: by it a program can ask the running game questions and press its keys. `tools\bridge.py` tells how. `tools\map.py` reads the scenarios from the files of the game. Where a comment names a report or an old source of the game, that is something that is not here.

## Credits

The code of the mod is free to use under the [MIT License](LICENSE). What it owes to others, and under which licences, stands in [CREDITS.md](CREDITS.md).
