# Slide Puzzle for Windows

A sliding tile puzzle that talks through your screen reader (JAWS, NVDA and others, via
Prism; a Windows voice if none is running). Numbered tiles are mixed up on a square board
with one blank space. Slide them until they read 1, 2, 3 and so on from the top left, row
by row, with the blank in the bottom right corner. Sizes 3 by 3, 4 by 4 and 5 by 5.

The easiest way: download `Slide-Puzzle-windows.zip` from the Releases page, unzip it, and run
`Slide Puzzle.exe`. Or, with Python and the packages in requirements.txt, start it with
`Start Slide Puzzle.bat`.
It opens on a size list, already on the size you played last: arrow to a size and press
Enter to start, or Escape to quit.

## Updates

Slide Puzzle looks for a newer version when it starts, and says nothing unless there is one.
Then you can update now, skip that version, or be asked again next time. Updating downloads
it, installs it and starts Slide Puzzle again; your settings and best scores are kept. If
you're in the middle of a puzzle, it waits until you've solved it or started a new one.

The Help menu (Alt+H) has "Check for updates", an item to turn off the check at the start,
the keys in a window to read at your own pace, and "About Slide Puzzle", which says which
version you have. The check asks GitHub for the newest version and sends nothing about you.

Version 1.0 can't update itself: download version 1.1 from the Releases page, unzip it, and
copy your `settings.json` from the old folder into the new one to keep your best scores.

## Keys

- Arrow keys: move around the board. You hear the tile, plus a tick that is higher for
  the top rows and panned left or right by column.
- Space or Enter: slide the tile you are on into the blank. It has to be in the same row
  or column as the blank; tiles in between slide along with it. Afterwards you are on the
  blank. A chime means a tile landed in its place.
- Home / End: first or last column of your row.
- Page Up / Page Down: top or bottom row of your column.
- G: go to the blank.
- R: read your row. C: read your column. B: read the whole board.
- S: status - where you are, the tile there and where it belongs, moves, time, tiles in
  place, and where the blank is.
- F1 or H: help.
- Ctrl+N: new puzzle. Ctrl+3, Ctrl+4, Ctrl+5: new puzzle of that size.
- Ctrl+M: sounds on or off.
- Alt+F4: quit.

The clock only runs while the window is active. The fewest moves for each size are
remembered in settings.json beside the program. Mouse users can click a tile to slide it.

Also available for the BTSpeak, where dots 1, 4, 3 and 6 move and space slides:
https://github.com/mcourcel/slide-puzzle-btspeak

MIT licensed - see LICENSE.
