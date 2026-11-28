"""Board, sounds and spoken text for Slide Puzzle. No wx in here, so it can be tested alone."""
import math
import os
import random


SIZES = [3, 4, 5]


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def duration(seconds):
    m, s = divmod(int(seconds), 60)
    if m:
        return f"{plural(m, 'minute')} {plural(s, 'second')}"
    return plural(s, "second")


def tile_name(t):
    return str(t) if t else "blank"


def where(row, col):
    return f"row {row + 1} column {col + 1}"


def size_name(n):
    return f"{n} by {n}, {n * n - 1} tiles"


class Board:
    def __init__(self, size):
        self.size = size
        self.tiles = list(range(1, size * size)) + [0]

    def at(self, row, col):
        return self.tiles[row * self.size + col]

    def blank(self):
        return divmod(self.tiles.index(0), self.size)

    def home(self, tile):
        return divmod(tile - 1, self.size)

    def placed(self):
        return sum(1 for i, t in enumerate(self.tiles) if t and t == i + 1)

    def solved(self):
        return self.placed() == self.size * self.size - 1

    def slide(self, row, col):
        """Slides the tile at row, col (and any between it and the blank) toward
        the blank. Returns the tiles moved, nearest the blank first, or an empty
        list if the tile is not in line with the blank."""
        br, bc = self.blank()
        if (row, col) == (br, bc) or (row != br and col != bc):
            return []
        dr = (row > br) - (row < br)
        dc = (col > bc) - (col < bc)
        moved = []
        r, c = br, bc
        while (r, c) != (row, col):
            nr, nc = r + dr, c + dc
            t = self.at(nr, nc)
            self.tiles[r * self.size + c] = t
            self.tiles[nr * self.size + nc] = 0
            moved.append(t)
            r, c = nr, nc
        return moved

    def shuffle(self):
        """Random legal moves of the blank, so the puzzle is always solvable."""
        n = self.size
        while True:
            last = None
            for _ in range(30 * n * n):
                br, bc = self.blank()
                options = [(br + dr, bc + dc) for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0))
                           if 0 <= br + dr < n and 0 <= bc + dc < n and (br + dr, bc + dc) != last]
                r, c = random.choice(options)
                last = (br, bc)
                self.slide(r, c)
            # put the blank back in the bottom right so every puzzle starts the same way
            br, bc = self.blank()
            if bc != n - 1:
                self.slide(br, n - 1)
            br, bc = self.blank()
            if br != n - 1:
                self.slide(n - 1, bc)
            if self.placed() <= (n * n - 1) // 3:
                return


class Game:
    """One puzzle: the board, the cursor and the move count. Methods return the text to speak
    and the sounds to play, so the window only has to pass them on."""

    def __init__(self, size):
        self.size = size
        self.board = Board(size)
        self.board.shuffle()
        self.row, self.col = self.board.blank()
        self.moves = 0
        self.played_seconds = 0.0

    def here(self):
        return tile_name(self.board.at(self.row, self.col))

    def status(self):
        b = self.board
        br, bc = b.blank()
        t = b.at(self.row, self.col)
        text = f"{where(self.row, self.col)}, {tile_name(t)}"
        if t:
            hr, hc = b.home(t)
            text += ", in place" if (hr, hc) == (self.row, self.col) else f", belongs at {where(hr, hc)}"
        text += (f". {plural(self.moves, 'move')}, {duration(self.played_seconds)}. "
                 f"{b.placed()} of {self.size * self.size - 1} tiles in place.")
        if t:
            text += f" Blank at {where(br, bc)}."
        return text

    def read_row(self):
        cells = [tile_name(self.board.at(self.row, c)) for c in range(self.size)]
        return f"Row {self.row + 1}: " + ", ".join(cells)

    def read_col(self):
        cells = [tile_name(self.board.at(r, self.col)) for r in range(self.size)]
        return f"Column {self.col + 1}: " + ", ".join(cells)

    def read_board(self):
        return ". ".join(f"Row {r + 1}: " + ", ".join(tile_name(self.board.at(r, c)) for c in range(self.size))
                         for r in range(self.size))

    def move_cursor(self, dr, dc):
        """Returns (text, sound) where sound is 'step' or 'bump'."""
        r, c = self.row + dr, self.col + dc
        if not (0 <= r < self.size and 0 <= c < self.size):
            return "edge", "bump"
        self.row, self.col = r, c
        return self.here(), "step"

    def jump(self, row, col):
        self.row, self.col = row, col
        return f"{self.here()}, {where(row, col)}", "step"

    def slide(self):
        """Returns (text, sounds)."""
        b = self.board
        t = b.at(self.row, self.col)
        if t == 0:
            return "This is the blank. Move to a tile in the same row or column.", ["error"]
        br, bc = b.blank()
        moved = b.slide(self.row, self.col)
        if not moved:
            return f"{t} can't slide. The blank is at {where(br, bc)}.", ["error"]
        self.moves += len(moved)
        if br == self.row:
            direction = "left" if bc < self.col else "right"
        else:
            direction = "up" if br < self.row else "down"
        # the cursor stays put, which is now the blank
        text = f"{', '.join(map(str, reversed(moved)))} {direction}"
        sounds = ["slide"]
        landed_home = [m for m in moved if b.tiles.index(m) == m - 1]
        if landed_home:
            sounds.append("home")
            text += ", " + ", ".join(map(str, landed_home)) + " in place"
        return text, sounds


# ---------------------------------------------------------------------------
# Sound (optional: the game works silently if pygame or audio is missing)
# ---------------------------------------------------------------------------

class Sounds:
    RATE = 44100

    def __init__(self):
        self.ok = False
        self.enabled = True
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import numpy as np
            import pygame
            pygame.mixer.pre_init(self.RATE, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
        except Exception:
            return
        self.np = np
        self.pygame = pygame
        self.cache = {}
        tone, noise = self._tone, self._noise
        self.bump = self._sound(tone(110, 0.09, "square", 0.6))
        self.slide = self._sound(noise(0.14, 0.05, smooth=30, vol=0.6) + tone(330, 0.14, "triangle", 0.3))
        self.home = self._sound(np.concatenate([tone(988, 0.05, "triangle", 0.5),
                                                tone(1319, 0.08, "triangle", 0.5)]))
        self.error = self._sound(tone(160, 0.25, "square", 0.5) + tone(168, 0.25, "square", 0.5))
        self.shuffle = self._sound(np.concatenate(
            [noise(0.06, 0.03, smooth=20, vol=0.5) for _ in range(6)]))
        self.win = self._sound(np.concatenate(
            [tone(f, 0.13) for f in (523, 659, 784, 1047)] + [tone(f, 0.11) for f in (784, 1047)]
            + [tone(1319, 0.5)]))
        self.ok = True

    def _env(self, n, attack=0.004, release=0.03):
        np = self.np
        env = np.ones(n)
        a = min(n, int(self.RATE * attack))
        r = min(n - a, int(self.RATE * release))
        if a:
            env[:a] = np.linspace(0, 1, a)
        if r:
            env[-r:] = np.linspace(1, 0, r)
        return env

    def _tone(self, freq, dur, shape="sine", vol=1.0):
        np = self.np
        t = np.arange(int(self.RATE * dur)) / self.RATE
        phase = 2 * np.pi * freq * t
        if shape == "square":
            wave = np.sign(np.sin(phase)) * 0.5
        elif shape == "triangle":
            wave = 2 / np.pi * np.arcsin(np.sin(phase))
        else:
            wave = (np.sin(phase) + 0.3 * np.sin(2 * phase)) / 1.3
        return wave * self._env(len(t)) * vol

    def _noise(self, dur, decay, smooth=8, vol=1.0):
        np = self.np
        n = int(self.RATE * dur)
        wave = np.convolve(np.random.uniform(-1, 1, n), np.ones(smooth) / smooth, "same")
        wave /= np.max(np.abs(wave))
        return wave * np.exp(-np.arange(n) / (self.RATE * decay)) * self._env(n) * vol

    def _sound(self, mono):
        np = self.np
        pcm = (np.clip(mono, -1, 1) * 32767 * 0.8).astype(np.int16)
        return self.pygame.sndarray.make_sound(np.ascontiguousarray(np.column_stack((pcm, pcm))))

    @staticmethod
    def _pan(col, size):
        angle = (col / (size - 1) if size > 1 else 0.5) * (math.pi / 2)
        return math.cos(angle), math.sin(angle)

    def _play(self, sound, col=None, size=3, volume=1.0):
        ch = self.pygame.mixer.find_channel(True)
        if col is None:
            ch.set_volume(volume, volume)
        else:
            left, right = self._pan(col, size)
            ch.set_volume(left * volume, right * volume)
        ch.play(sound)

    def step(self, row, col, size):
        """A tick placed left to right by column, higher pitched toward the top row."""
        if not (self.ok and self.enabled):
            return
        key = (row, size)
        if key not in self.cache:
            freq = 1600 * (0.75 ** row)
            self.cache[key] = self._sound(self._tone(freq, 0.03, "triangle", 0.6))
        self._play(self.cache[key], col, size, 0.7)

    def play(self, name, col=None, size=3):
        if self.ok and self.enabled:
            self._play(getattr(self, name), col, size)

    def close(self):
        if self.ok:
            self.pygame.mixer.quit()
