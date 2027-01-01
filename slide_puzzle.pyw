"""Slide Puzzle for Windows - a sliding tile puzzle that talks through your screen reader.

The numbered tiles are mixed up on a square board with one blank space. Slide tiles into the
blank until they read 1, 2, 3 ... from the top left, row by row, with the blank in the bottom
right corner. Speech goes through the running screen reader (JAWS, NVDA, ...) using Prism.
F1 lists the keys.
"""
import json
import os
import sys

import wx

import updater
from puzzle_logic import SIZES, Game, Sounds, duration, plural, size_name, where

try:
    import prism
except Exception:
    prism = None

APP_NAME = "Slide Puzzle"
VERSION = "1.1.0"   # the release's tag on GitHub, without the v
REPO = "mcourcel/slide-puzzle-windows"
RELEASE_ZIP = "Slide-Puzzle-windows.zip"
ABOUT_TEXT = """A sliding tile puzzle that talks through your screen reader.

Made by Martin Courcelles, with Claude. Free to use and share, under the MIT license."""
APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")

KEYS_HELP = """Slide the tiles until they read 1, 2, 3 and so on from the top left, row by row, with the blank in the bottom right corner.

Arrow keys: move around the board. You hear the tile you land on, a tick that is higher for the top rows and panned left or right by column.
Space or Enter: slide the tile you are on into the blank. It has to be in the same row or column as the blank; tiles in between slide along with it. Afterwards you are on the blank. A chime means a tile landed in its place.
Home and End: first or last column of the row.
Page Up and Page Down: top or bottom row of the column.
G: go to the blank.
R: read your row.
C: read your column.
B: read the whole board.
S: status - where you are, the tile there and where it belongs, moves, time, tiles in place, and where the blank is.
F1 or H: this help.

Ctrl+N: new puzzle.
Ctrl+3, Ctrl+4, Ctrl+5: new puzzle of that size.
Ctrl+M: sounds on or off.
Alt+F4: quit.

The clock only runs while the puzzle window is active. The fewest moves for each size are remembered.

The Help menu, Alt+H, has these keys to read at your own pace, Check for updates, and About, which says which version you have."""


class Speech:
    """Speaks (and brailles) through the running screen reader with Prism. Falls back to a
    Windows voice when no screen reader is running, since the game is useless silent."""

    def __init__(self):
        self._ctx = None
        if prism:
            try:
                self._ctx = prism.Context()
            except Exception:
                self._ctx = None

    def say(self, text, interrupt=True):
        if not self._ctx:
            return
        try:
            # Asked each time, so a screen reader started after the game is still found.
            backend = self._ctx.acquire_best()
            if backend.features.supports_output:
                backend.output(text, interrupt=interrupt)
            else:
                backend.speak(text, interrupt=interrupt)
        except Exception:
            pass


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(settings):
    try:
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=1)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass


class BoardAccessible(wx.Accessible):
    """Gives the board a name for the screen reader instead of an unnamed pane."""

    def __init__(self, win, frame):
        super().__init__(win)
        self.frame = frame

    def GetName(self, childId):
        return wx.ACC_OK, "Puzzle board"

    def GetDescription(self, childId):
        return wx.ACC_OK, "Arrow keys move, space slides, F1 for help"

    def GetRole(self, childId):
        return wx.ACC_OK, wx.ROLE_SYSTEM_CLIENT


class BoardPanel(wx.Panel):
    def __init__(self, parent, frame):
        super().__init__(parent, style=wx.WANTS_CHARS | wx.FULL_REPAINT_ON_RESIZE)
        self.frame = frame
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetMinSize((360, 360))
        try:
            self.SetAccessible(BoardAccessible(self, frame))
        except Exception:
            pass
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_KEY_DOWN, frame.on_key)
        self.Bind(wx.EVT_SET_FOCUS, lambda e: (self.Refresh(), e.Skip()))
        self.Bind(wx.EVT_KILL_FOCUS, lambda e: (self.Refresh(), e.Skip()))
        self.Bind(wx.EVT_LEFT_DOWN, self.on_click)

    def _geometry(self):
        w, h = self.GetClientSize()
        n = self.frame.game.size
        side = max(min(w, h) - 20, n)
        cell = side // n
        x0 = (w - cell * n) // 2
        y0 = (h - cell * n) // 2
        return n, cell, x0, y0

    def on_click(self, event):
        """Clicking a tile puts the cursor there and slides it, for mouse users."""
        n, cell, x0, y0 = self._geometry()
        x, y = event.GetPosition()
        col, row = (x - x0) // cell, (y - y0) // cell
        self.SetFocus()
        if 0 <= row < n and 0 <= col < n:
            self.frame.game.row, self.frame.game.col = row, col
            self.frame.do_slide()

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        bg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
        fg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
        face = wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE)
        hilite = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHT)
        dc.SetBackground(wx.Brush(bg))
        dc.Clear()
        game = self.frame.game
        n, cell, x0, y0 = self._geometry()
        font = self.GetFont()
        font.SetPointSize(max(10, cell // 3))
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        dc.SetFont(font)
        dc.SetTextForeground(fg)
        in_place = wx.Colour(150, 220, 150)
        for r in range(n):
            for c in range(n):
                t = game.board.at(r, c)
                x, y = x0 + c * cell, y0 + r * cell
                if t:
                    dc.SetPen(wx.Pen(fg, 1))
                    dc.SetBrush(wx.Brush(in_place if game.board.home(t) == (r, c) else face))
                    dc.DrawRoundedRectangle(x + 3, y + 3, cell - 6, cell - 6, 6)
                    label = str(t)
                    tw, th = dc.GetTextExtent(label)
                    dc.SetTextForeground(wx.BLACK if game.board.home(t) == (r, c) else fg)
                    dc.DrawText(label, x + (cell - tw) // 2, y + (cell - th) // 2)
                    dc.SetTextForeground(fg)
        # cursor
        width = 5 if self.HasFocus() else 2
        dc.SetPen(wx.Pen(hilite, width))
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        dc.DrawRectangle(x0 + game.col * cell + 1, y0 + game.row * cell + 1, cell - 2, cell - 2)


class PuzzleFrame(wx.Frame):
    def __init__(self, settings, size):
        super().__init__(None, title=APP_NAME, size=(560, 640))
        self.settings = settings
        self.speech = Speech()
        self.sounds = Sounds()
        self.sounds.enabled = self.settings.get("sounds", True)
        self.game = Game(size)
        self.settings["size"] = size
        save_settings(self.settings)
        self.solved = False
        self.active = True

        self.updates = updater.Updates(
            self, APP_NAME, VERSION, REPO, RELEASE_ZIP, ABOUT_TEXT, self.say, self.settings.get, self.put_setting,
            os.path.join(os.environ.get("LOCALAPPDATA") or APP_DIR, "Slide Puzzle"),
            occupied=lambda: self.game.moves > 0 and not self.solved)
        self._build_menu()
        self.board = BoardPanel(self, self)
        self.CreateStatusBar()
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.board, 1, wx.EXPAND)
        self.SetSizer(sizer)

        self.clock = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_tick, self.clock)
        self.clock.Start(1000)
        self.Bind(wx.EVT_ACTIVATE, self.on_activate)
        self.Bind(wx.EVT_CLOSE, self.on_close)

        self.update_view()
        self.board.SetFocus()
        best = self.settings.get(f"best{self.game.size}")
        # wait for the screen reader to finish announcing the new window
        wx.CallLater(700, self.say, f"Slide Puzzle, {size_name(self.game.size)}."
                     + (f" Best {plural(best, 'move')}." if best else "")
                     + " Shuffled. You are on the blank, in the bottom right corner. F1 for help.")

    # ----- setup ---------------------------------------------------------------

    def _build_menu(self):
        bar = wx.MenuBar()
        game = wx.Menu()
        item = game.Append(wx.ID_NEW, "&New puzzle\tCtrl+N")
        self.Bind(wx.EVT_MENU, lambda e: self.new_game(self.game.size), item)
        game.AppendSeparator()
        self.size_items = {}
        for n in SIZES:
            item = game.AppendRadioItem(wx.ID_ANY, f"&{n} by {n}\tCtrl+{n}")
            self.size_items[n] = item
            self.Bind(wx.EVT_MENU, lambda e, n=n: self.new_game(n), item)
        game.AppendSeparator()
        self.sound_item = game.AppendCheckItem(wx.ID_ANY, "&Sounds\tCtrl+M")
        self.sound_item.Check(self.settings.get("sounds", True))
        self.Bind(wx.EVT_MENU, self.on_toggle_sounds, self.sound_item)
        game.AppendSeparator()
        item = game.Append(wx.ID_EXIT, "E&xit\tAlt+F4")
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), item)
        bar.Append(game, "&Game")

        helpm = wx.Menu()
        item = helpm.Append(wx.ID_HELP, "&Keys\tF1")
        self.Bind(wx.EVT_MENU, lambda e: self.say_help(), item)
        item = helpm.Append(wx.ID_ANY, "&Read the keys in a window")
        self.Bind(wx.EVT_MENU, self.on_read_keys, item)
        helpm.AppendSeparator()
        item = helpm.Append(wx.ID_ANY, "Check for &updates")
        self.Bind(wx.EVT_MENU, lambda e: self.updates.check(), item)
        item = helpm.AppendCheckItem(wx.ID_ANY, "Check for updates when Slide Puzzle &starts")
        item.Check(self.updates.at_start())
        self.Bind(wx.EVT_MENU, lambda e: self.updates.toggle_at_start(), item)
        helpm.AppendSeparator()
        item = helpm.Append(wx.ID_ABOUT, "&About Slide Puzzle")
        self.Bind(wx.EVT_MENU, lambda e: self.updates.about(), item)
        bar.Append(helpm, "&Help")
        self.SetMenuBar(bar)

    # ----- output --------------------------------------------------------------

    def say(self, text):
        self.speech.say(text)
        self.SetStatusText(text)

    def update_view(self):
        g = self.game
        self.size_items[g.size].Check(True)
        self.SetTitle(f"{APP_NAME} - {g.size} by {g.size}, {plural(g.moves, 'move')}")
        self.board.Refresh()

    def say_help(self):
        self.say(KEYS_HELP.replace("\n\n", " ").replace("\n", " "))

    # ----- game flow -----------------------------------------------------------

    def new_game(self, size):
        self.sounds.play("shuffle")
        self.game = Game(size)
        self.solved = False
        self.settings["size"] = size
        save_settings(self.settings)
        self.update_view()
        best = self.settings.get(f"best{size}")
        self.say(f"New puzzle, {size_name(size)}."
                 + (f" Best {plural(best, 'move')}." if best else "")
                 + f" {self.game.board.placed()} tiles in place. You are on the blank, in the bottom right corner.")
        self.board.SetFocus()

    def do_slide(self):
        if self.solved:
            self.new_game(self.game.size)
            return
        g = self.game
        text, names = g.slide()
        for name in names:
            self.sounds.play(name, None if name == "home" else g.col, g.size)
        self.update_view()
        if g.board.solved():
            self.on_solved(text)
        else:
            self.say(text)

    def on_solved(self, last_move):
        g = self.game
        self.solved = True
        msg = f"Solved in {plural(g.moves, 'move')}, {duration(g.played_seconds)}."
        key = f"best{g.size}"
        best = self.settings.get(key)
        if not best or g.moves < best:
            self.settings[key] = g.moves
            save_settings(self.settings)
            if best:
                msg += " New best!"
        else:
            msg += f" Best {plural(best, 'move')}."
        msg += " Press Enter for a new puzzle."
        self.speech.say(last_move)
        wx.CallLater(300, self.sounds.play, "win")
        wx.CallLater(1700, self.say, msg)

    # ----- events --------------------------------------------------------------

    def on_key(self, event):
        key = event.GetKeyCode()
        mods = event.GetModifiers()
        if mods not in (wx.MOD_NONE, wx.MOD_SHIFT):
            event.Skip()          # leave Ctrl and Alt combinations to the menu
            return
        g = self.game
        moves = {wx.WXK_UP: (-1, 0), wx.WXK_DOWN: (1, 0), wx.WXK_LEFT: (0, -1), wx.WXK_RIGHT: (0, 1),
                 wx.WXK_NUMPAD_UP: (-1, 0), wx.WXK_NUMPAD_DOWN: (1, 0),
                 wx.WXK_NUMPAD_LEFT: (0, -1), wx.WXK_NUMPAD_RIGHT: (0, 1)}
        if key in moves:
            text, sound = g.move_cursor(*moves[key])
            if sound == "bump":
                self.sounds.play("bump", g.col, g.size)
            else:
                self.sounds.step(g.row, g.col, g.size)
            self.board.Refresh()
            self.say(text)
        elif key in (wx.WXK_HOME, wx.WXK_END, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN, ord("G")):
            if key == wx.WXK_HOME:
                r, c = g.row, 0
            elif key == wx.WXK_END:
                r, c = g.row, g.size - 1
            elif key == wx.WXK_PAGEUP:
                r, c = 0, g.col
            elif key == wx.WXK_PAGEDOWN:
                r, c = g.size - 1, g.col
            else:
                r, c = g.board.blank()
            text, _ = g.jump(r, c)
            self.sounds.step(r, c, g.size)
            self.board.Refresh()
            self.say(text)
        elif key in (wx.WXK_SPACE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.do_slide()
        elif key == ord("R"):
            self.say(g.read_row())
        elif key == ord("C"):
            self.say(g.read_col())
        elif key == ord("B"):
            self.say(g.read_board())
        elif key == ord("S"):
            self.say(("Solved. " if self.solved else "") + g.status())
        elif key in (ord("H"), wx.WXK_F1):
            self.say_help()
        else:
            event.Skip()

    def on_tick(self, event):
        if self.active and not self.solved:
            self.game.played_seconds += 1

    def on_activate(self, event):
        self.active = event.GetActive()
        event.Skip()

    def on_toggle_sounds(self, event):
        on = self.sound_item.IsChecked()
        self.sounds.enabled = on
        self.settings["sounds"] = on
        save_settings(self.settings)
        self.say("Sounds on" if on else "Sounds off")

    def put_setting(self, key, value):
        self.settings[key] = value
        save_settings(self.settings)

    def on_read_keys(self, event):
        with updater.TextDialog(self, "Slide Puzzle keys", KEYS_HELP, [(wx.ID_CANCEL, "Close")]) as dialog:
            dialog.ShowModal()

    def on_close(self, event):
        self.clock.Stop()
        self.sounds.close()
        event.Skip()


def choose_size(settings):
    """The start screen: a list of sizes, starting on the last one played. Returns the
    size, or None if the player cancels, which quits."""
    choices = []
    for n in SIZES:
        best = settings.get(f"best{n}")
        choices.append(size_name(n) + (f", best {plural(best, 'move')}" if best else ""))
    last = settings.get("size", 3)
    dlg = wx.SingleChoiceDialog(None, "Choose a size, then press Enter to start. Escape quits.",
                                f"{APP_NAME} - choose a size", choices)
    dlg.SetSelection(SIZES.index(last) if last in SIZES else 0)
    try:
        if dlg.ShowModal() != wx.ID_OK:
            return None
        return SIZES[dlg.GetSelection()]
    finally:
        dlg.Destroy()


def main():
    if updater.finish_update(APP_NAME):
        return
    app = wx.App()
    settings = load_settings()
    size = choose_size(settings)
    if size is None:
        return
    frame = PuzzleFrame(settings, size)
    frame.Show()
    frame.updates.started()
    app.MainLoop()


if __name__ == "__main__":
    main()
