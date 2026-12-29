# extendable_packages/vscode_nano.py
# VSCode-Nano: A lightweight VSCode-inspired terminal editor in nano package format for RFLang.
# Install via: install extendable_packages/vscode_nano.py
# Commands: vsnano [file...], code [file...]

import copy
import os
import re
import shutil
import sys

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import termios
    import tty

# ---------------- ANSI Colors & Terminal Helpers ----------------
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
REV = "\033[7m"

FG_BLUE = "\033[94m"
FG_CYAN = "\033[96m"
FG_GREEN = "\033[92m"
FG_YELLOW = "\033[93m"
FG_MAGENTA = "\033[95m"
FG_GRAY = "\033[90m"
FG_WHITE = "\033[97m"
BG_STATUS = "\033[44m\033[97m"
BG_TAB_ACT = "\033[46m\033[30m"
BG_TAB_IDLE = "\033[100m\033[97m"
BG_KEY = "\033[47m\033[30m"

LANG_MAP = {
    ".py": "Python",
    ".rfe": "RFLang",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".c": "C",
    ".h": "C Header",
    ".cpp": "C++",
    ".sql": "SQL",
    ".json": "JSON",
    ".html": "HTML",
    ".md": "Markdown",
    ".bat": "Batch",
    ".txt": "Plain Text",
}

KW_RE = re.compile(
    r"\b(if|else|elif|then|for|while|return|yield|break|continue|function|class|import|from|as|def|"
    r"try|except|finally|with|lambda|and|or|not|in|like|True|False|None|var|let|const|echo|set|"
    r"move|mkd|rmd|copy|cut|paste|undo|redo|history|define|list|run|load|install|uninstall|custom|"
    r"request|tracert|dnsqerry|ipcfg|systeminfo|calc|test|SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|CREATE)\b"
)
STR_RE = re.compile(r'("[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\')')
NUM_RE = re.compile(r"\b(?:0x[0-9A-Fa-f]+|\d+\.\d+|\d+)\b")


def _enable_ansi():
    if not IS_WIN:
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        kernel32.SetConsoleMode(handle, ctypes.c_uint32(mode.value | 0x0004))
    except Exception:
        pass


def _term_size():
    sz = shutil.get_terminal_size((100, 28))
    return max(60, sz.columns), max(16, sz.lines)


def _detect_lang(path):
    if not path:
        return "Plain Text"
    ext = os.path.splitext(path)[1].lower()
    return LANG_MAP.get(ext, "Plain Text")


def highlight_line(line, ext):
    """Syntax-highlight a single line without external dependencies."""
    stripped = line.lstrip()
    ext = (ext or "").lower()
    if (ext in (".py", ".rfe", ".sh", "") and stripped.startswith("#")) or (
        ext in (".js", ".ts", ".c", ".h", ".cpp") and stripped.startswith("//")
    ) or (ext == ".sql" and stripped.startswith("--")):
        return FG_GRAY + line + RESET

    slots = []

    def _keep_str(m):
        slots.append(m.group(0))
        return f"\x01{len(slots) - 1}\x01"

    tmp = STR_RE.sub(_keep_str, line)
    tmp = NUM_RE.sub(lambda m: FG_YELLOW + m.group(0) + RESET, tmp)
    tmp = KW_RE.sub(lambda m: FG_BLUE + m.group(0) + RESET, tmp)
    return re.sub(r"\x01(\d+)\x01", lambda m: FG_GREEN + slots[int(m.group(1))] + RESET, tmp)


def _visible_clip(text, max_width):
    """Clip plain text cleanly to max_width."""
    if max_width <= 0:
        return ""
    if len(text) <= max_width:
        return text
    return text[: max_width - 1] + "…" if max_width > 1 else text[:max_width]


# ---------------- Raw Keyboard Input ----------------
def _get_key():
    """
    Return (kind, val) for editor & navigation keys.
    """
    if IS_WIN:
        ch = msvcrt.getwch()
        ctrl_map = {
            "\x02": "CTRL_B", "\x05": "CTRL_E", "\x06": "CTRL_F", "\x07": "CTRL_G",
            "\x0b": "CTRL_K", "\x0f": "CTRL_O", "\x10": "CTRL_P", "\x12": "CTRL_R",
            "\x13": "CTRL_S", "\x14": "CTRL_T", "\x15": "CTRL_U", "\x17": "CTRL_W",
            "\x18": "CTRL_X", "\x19": "CTRL_Y", "\x1a": "CTRL_Z",
        }
        if ch in ctrl_map:
            return (ctrl_map[ch], None)
        if ch == "\r":
            return ("ENTER", None)
        if ch == "\t":
            return ("TAB", None)
        if ch == "\x08":
            return ("BACKSPACE", None)
        if ch == "\x1b":
            return ("ESC", None)
        if ch in ("\x00", "\xe0"):
            k = msvcrt.getwch()
            ext_map = {
                "H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT",
                "G": "HOME", "O": "END", "I": "PGUP", "Q": "PGDN", "S": "DELETE",
            }
            return (ext_map.get(k, "ESC"), None)
        return ("CHAR", ch)

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        code = ord(ch)
        ctrl_codes = {
            2: "CTRL_B", 5: "CTRL_E", 6: "CTRL_F", 7: "CTRL_G",
            11: "CTRL_K", 15: "CTRL_O", 16: "CTRL_P", 18: "CTRL_R",
            19: "CTRL_S", 20: "CTRL_T", 21: "CTRL_U", 23: "CTRL_W",
            24: "CTRL_X", 25: "CTRL_Y", 26: "CTRL_Z",
        }
        if code in ctrl_codes:
            return (ctrl_codes[code], None)
        if code in (10, 13):
            return ("ENTER", None)
        if code == 9:
            return ("TAB", None)
        if code in (127, 8):
            return ("BACKSPACE", None)
        if code == 27:
            nxt = sys.stdin.read(1)
            if nxt == "[":
                nxt2 = sys.stdin.read(1)
                if nxt2 == "A":
                    return ("UP", None)
                if nxt2 == "B":
                    return ("DOWN", None)
                if nxt2 == "C":
                    return ("RIGHT", None)
                if nxt2 == "D":
                    return ("LEFT", None)
                if nxt2 == "H":
                    return ("HOME", None)
                if nxt2 == "F":
                    return ("END", None)
                if nxt2 in ("1", "3", "4", "5", "6", "7", "8"):
                    tail = sys.stdin.read(1)
                    if nxt2 == "3" and tail == "~":
                        return ("DELETE", None)
                    if nxt2 in ("1", "7") and tail == "~":
                        return ("HOME", None)
                    if nxt2 in ("4", "8") and tail == "~":
                        return ("END", None)
                    if nxt2 == "5" and tail == "~":
                        return ("PGUP", None)
                    if nxt2 == "6" and tail == "~":
                        return ("PGDN", None)
            return ("ESC", None)
        return ("CHAR", ch)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


# ---------------- Storage Abstraction (Host PC + RFLang VFS) ----------------
def _read_target(filepath, ctx):
    """Load file from Host PC or RFLang virtual filesystem. Returns (lines, source_kind, vfs_dir_id)."""
    if filepath and os.path.isfile(filepath):
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
        return (lines or [""], "host", None)

    conn = ctx.get("conn") if ctx else None
    cwd = ctx.get("cwd") if ctx else None
    if conn is not None and cwd is not None and filepath:
        from db import find_child, read_file_content, resolve_path
        node_id = resolve_path(conn, cwd, filepath)
        if node_id is None:
            child = find_child(conn, cwd, filepath)
            if child and child[1] == "file":
                node_id = child[0]
        if node_id is not None:
            row = conn.execute("SELECT type FROM cmd WHERE id=?", (node_id,)).fetchone()
            if row and row[0] == "file":
                content = read_file_content(conn, node_id)
                return (content.splitlines() or [""], "vfs", cwd)
        # New file inside VFS if not an explicit host path
        if not os.path.isabs(filepath) and not filepath.startswith("./"):
            return ([""], "vfs", cwd)

    return ([""], "host", None)


def _write_target(tab, ctx):
    """Save tab contents to Host PC or RFLang VFS."""
    text = "\n".join(tab.lines)
    if tab.source_kind == "vfs" and ctx and ctx.get("conn") is not None:
        from db import create_file_record, resolve_path
        conn = ctx["conn"]
        dest_dir = tab.vfs_dir_id or ctx["cwd"]
        fname = tab.filepath
        if "/" in fname:
            parent_p, base_p = fname.rsplit("/", 1)
            resolved = resolve_path(conn, dest_dir, parent_p or "/")
            if resolved is None:
                raise FileNotFoundError(f"Virtual folder '{parent_p}' not found.")
            dest_dir = resolved
            fname = base_p
        create_file_record(conn, dest_dir, fname, text)
        return
    with open(tab.filepath, "w", encoding="utf-8") as f:
        f.write(text)


def _list_explorer_entries(explorer_dir, vfs_dir_id, ctx):
    """Return [(label, kind, payload), ...] for VSCode Explorer Sidebar."""
    entries = []
    if vfs_dir_id is not None and ctx and ctx.get("conn") is not None:
        from db import list_children, path_string
        conn = ctx["conn"]
        cur_path = path_string(conn, vfs_dir_id)
        if cur_path != "/":
            entries.append((".. (up)", "vfs_up", None))
        for cid, name, ctype in list_children(conn, vfs_dir_id):
            icon = "[V]" if ctype == "vcc" else ("[D]" if ctype == "folder" else "   ")
            entries.append((f"{icon} {name}", f"vfs_{ctype}", (cid, name)))
        return cur_path, entries

    cur_dir = os.path.abspath(explorer_dir or ".")
    parent = os.path.dirname(cur_dir)
    if parent != cur_dir:
        entries.append((".. (up)", "host_up", parent))
    try:
        names = sorted(os.listdir(cur_dir), key=lambda n: (not os.path.isdir(os.path.join(cur_dir, n)), n.lower()))
        for n in names:
            if n.startswith(".") or n == "__pycache__":
                continue
            full = os.path.join(cur_dir, n)
            if os.path.isdir(full):
                entries.append((f"[D] {n}", "host_dir", full))
            else:
                entries.append((f"    {n}", "host_file", full))
    except OSError:
        pass
    return cur_dir, entries


# ---------------- Core Editor Model ----------------
class TabBuffer:
    def __init__(self, filepath=None, lines=None, source_kind="host", vfs_dir_id=None):
        self.filepath = filepath
        self.lines = list(lines) if lines else [""]
        self.source_kind = source_kind
        self.vfs_dir_id = vfs_dir_id
        self.cursor_row = 0
        self.cursor_col = 0
        self.scroll_top = 0
        self.modified = False
        self.undo_stack = []
        self.redo_stack = []

    @property
    def title(self):
        return os.path.basename(self.filepath) if self.filepath else "untitled"

    @property
    def language(self):
        return _detect_lang(self.filepath)

    def clamp(self):
        self.cursor_row = max(0, min(self.cursor_row, len(self.lines) - 1))
        self.cursor_col = max(0, min(self.cursor_col, len(self.lines[self.cursor_row])))

    def push_undo(self):
        self.undo_stack.append((copy.deepcopy(self.lines), self.cursor_row, self.cursor_col, self.modified))
        if len(self.undo_stack) > 100:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append((copy.deepcopy(self.lines), self.cursor_row, self.cursor_col, self.modified))
        lines, row, col, mod = self.undo_stack.pop()
        self.lines = lines
        self.cursor_row = row
        self.cursor_col = col
        self.modified = mod
        self.clamp()
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append((copy.deepcopy(self.lines), self.cursor_row, self.cursor_col, self.modified))
        lines, row, col, mod = self.redo_stack.pop()
        self.lines = lines
        self.cursor_row = row
        self.cursor_col = col
        self.modified = mod
        self.clamp()
        return True


class VSCodeNanoEditor:
    def __init__(self, filepaths=None, ctx=None):
        self.ctx = ctx or {}
        self.tabs = []
        self.active_idx = 0
        self.sidebar_open = True
        self.sidebar_focused = False
        self.sidebar_cursor = 0
        self.explorer_host_dir = os.getcwd()
        self.explorer_vfs_id = self.ctx.get("cwd") if self.ctx.get("conn") is not None else None
        self.line_clipboard = ""
        self.last_search = ""
        self.status_msg = "Ready"

        if filepaths:
            for fp in filepaths:
                self.open_file(fp)
        else:
            kind = "vfs" if self.explorer_vfs_id is not None else "host"
            self.tabs.append(TabBuffer(filepath=None, lines=[""], source_kind=kind, vfs_dir_id=self.explorer_vfs_id))

    @property
    def tab(self):
        return self.tabs[self.active_idx]

    def open_file(self, filepath):
        for i, t in enumerate(self.tabs):
            if t.filepath == filepath:
                self.active_idx = i
                self.status_msg = f"Switched to {t.title}"
                return
        lines, kind, vfs_dir = _read_target(filepath, self.ctx)
        self.tabs.append(TabBuffer(filepath=filepath, lines=lines, source_kind=kind, vfs_dir_id=vfs_dir))
        self.active_idx = len(self.tabs) - 1
        self.status_msg = f"Opened {self.tab.title}"

    def new_untitled_tab(self):
        kind = "vfs" if self.explorer_vfs_id is not None else "host"
        self.tabs.append(TabBuffer(filepath=None, lines=[""], source_kind=kind, vfs_dir_id=self.explorer_vfs_id))
        self.active_idx = len(self.tabs) - 1
        self.status_msg = "Created new untitled tab"

    def close_active_tab(self):
        if len(self.tabs) == 1:
            self.tabs[0] = TabBuffer(filepath=None, lines=[""], source_kind=self.tabs[0].source_kind, vfs_dir_id=self.tabs[0].vfs_dir_id)
            self.status_msg = "Reset buffer"
            return
        closed = self.tabs.pop(self.active_idx)
        self.active_idx = max(0, min(self.active_idx, len(self.tabs) - 1))
        self.status_msg = f"Closed {closed.title}"

    def next_tab(self):
        if len(self.tabs) > 1:
            self.active_idx = (self.active_idx + 1) % len(self.tabs)
            self.status_msg = f"Tab: {self.tab.title}"

    def insert_char(self, ch):
        t = self.tab
        t.push_undo()
        line = t.lines[t.cursor_row]
        t.lines[t.cursor_row] = line[: t.cursor_col] + ch + line[t.cursor_col :]
        t.cursor_col += len(ch)
        t.modified = True

    def insert_newline(self):
        t = self.tab
        t.push_undo()
        line = t.lines[t.cursor_row]
        left, right = line[: t.cursor_col], line[t.cursor_col :]
        indent = re.match(r"^\s*", left).group(0)
        if left.rstrip().endswith((":", "{")):
            indent += "    "
        t.lines[t.cursor_row] = left
        t.lines.insert(t.cursor_row + 1, indent + right)
        t.cursor_row += 1
        t.cursor_col = len(indent)
        t.modified = True

    def backspace(self):
        t = self.tab
        if t.cursor_col == 0 and t.cursor_row == 0:
            return
        t.push_undo()
        if t.cursor_col > 0:
            line = t.lines[t.cursor_row]
            t.lines[t.cursor_row] = line[: t.cursor_col - 1] + line[t.cursor_col :]
            t.cursor_col -= 1
        else:
            prev_len = len(t.lines[t.cursor_row - 1])
            t.lines[t.cursor_row - 1] += t.lines[t.cursor_row]
            t.lines.pop(t.cursor_row)
            t.cursor_row -= 1
            t.cursor_col = prev_len
        t.modified = True
        t.clamp()

    def delete_char(self):
        t = self.tab
        line = t.lines[t.cursor_row]
        if t.cursor_col < len(line):
            t.push_undo()
            t.lines[t.cursor_row] = line[: t.cursor_col] + line[t.cursor_col + 1 :]
            t.modified = True
        elif t.cursor_row < len(t.lines) - 1:
            t.push_undo()
            t.lines[t.cursor_row] += t.lines.pop(t.cursor_row + 1)
            t.modified = True

    def cut_line(self):
        t = self.tab
        t.push_undo()
        self.line_clipboard = t.lines[t.cursor_row]
        if len(t.lines) > 1:
            t.lines.pop(t.cursor_row)
        else:
            t.lines[0] = ""
        t.modified = True
        t.clamp()
        self.status_msg = "Cut line to clipboard"

    def paste_line(self):
        if self.line_clipboard == "" and not self.tab.lines:
            return
        t = self.tab
        t.push_undo()
        t.lines.insert(t.cursor_row + 1, self.line_clipboard)
        t.cursor_row += 1
        t.cursor_col = len(self.line_clipboard)
        t.modified = True
        self.status_msg = "Pasted line"

    def find_next(self, query):
        if not query:
            return False
        self.last_search = query
        t = self.tab
        total = len(t.lines)
        for offset in range(total + 1):
            r = (t.cursor_row + offset) % total
            start_col = t.cursor_col + 1 if offset == 0 else 0
            idx = t.lines[r].find(query, start_col)
            if idx != -1:
                t.cursor_row = r
                t.cursor_col = idx
                self.status_msg = f"Found '{query}' at Ln {r + 1}, Col {idx + 1}"
                return True
        self.status_msg = f"'{query}' not found"
        return False

    def replace_all(self, query, replacement):
        if not query:
            return 0
        t = self.tab
        count = sum(line.count(query) for line in t.lines)
        if count == 0:
            self.status_msg = f"'{query}' not found"
            return 0
        t.push_undo()
        t.lines = [line.replace(query, replacement) for line in t.lines]
        t.modified = True
        t.clamp()
        self.status_msg = f"Replaced {count} occurrence(s)"
        return count

    def goto_line(self, line_num):
        t = self.tab
        t.cursor_row = max(0, min(line_num - 1, len(t.lines) - 1))
        t.cursor_col = 0
        self.status_msg = f"Jumped to line {t.cursor_row + 1}"

    def save_tab(self, new_path=None):
        t = self.tab
        if new_path:
            t.filepath = new_path
        if not t.filepath:
            return False
        _write_target(t, self.ctx)
        t.modified = False
        self.status_msg = f"Saved {t.title}"
        return True

    def move_cursor(self, direction, page_rows=15):
        t = self.tab
        if direction == "UP":
            t.cursor_row -= 1
        elif direction == "DOWN":
            t.cursor_row += 1
        elif direction == "LEFT":
            if t.cursor_col > 0:
                t.cursor_col -= 1
            elif t.cursor_row > 0:
                t.cursor_row -= 1
                t.cursor_col = len(t.lines[t.cursor_row])
        elif direction == "RIGHT":
            if t.cursor_col < len(t.lines[t.cursor_row]):
                t.cursor_col += 1
            elif t.cursor_row < len(t.lines) - 1:
                t.cursor_row += 1
                t.cursor_col = 0
        elif direction == "HOME":
            t.cursor_col = 0
        elif direction == "END":
            t.cursor_col = len(t.lines[t.cursor_row])
        elif direction == "PGUP":
            t.cursor_row -= page_rows
        elif direction == "PGDN":
            t.cursor_row += page_rows
        t.clamp()

    def render(self):
        cols, rows = _term_size()
        t = self.tab
        body_rows = max(6, rows - 5)  # top tab bar (1) + explorer header (1) + status (1) + 2 nano footer lines (2)

        if t.cursor_row < t.scroll_top:
            t.scroll_top = t.cursor_row
        elif t.cursor_row >= t.scroll_top + body_rows:
            t.scroll_top = t.cursor_row - body_rows + 1

        out = ["\033[H\033[2J"]

        # 1. Top VSCode-Nano Tab Bar
        tab_pieces = [f"{BOLD}{FG_CYAN} VSCODE-NANO {RESET}"]
        for idx, tb in enumerate(self.tabs):
            mark = "*" if tb.modified else ""
            lbl = f" {idx + 1}:{tb.title}{mark} "
            if idx == self.active_idx:
                tab_pieces.append(f"{BG_TAB_ACT}{BOLD}{lbl}{RESET}")
            else:
                tab_pieces.append(f"{BG_TAB_IDLE}{lbl}{RESET}")
        out.append(" ".join(tab_pieces))

        # 2. Explorer Sidebar + Editor Split
        sidebar_w = 24 if self.sidebar_open and cols >= 75 else 0
        editor_w = cols - (sidebar_w + 1 if sidebar_w else 0)
        exp_path, exp_entries = _list_explorer_entries(self.explorer_host_dir, self.explorer_vfs_id, self.ctx)
        if exp_entries:
            self.sidebar_cursor = max(0, min(self.sidebar_cursor, len(exp_entries) - 1))

        # Sub-header bar
        if sidebar_w:
            s_hdr = _visible_clip(f"EXPLORER ({os.path.basename(exp_path) or '/'})", sidebar_w).ljust(sidebar_w)
            focus_tag = f"{FG_YELLOW}[EXPLORER]{RESET}" if self.sidebar_focused else f"{FG_CYAN}[EDITOR]{RESET}"
            e_hdr = f" {focus_tag} {t.filepath or 'untitled'} ({t.language})"
            out.append(f"{DIM}{s_hdr}{RESET}│{e_hdr}")
        else:
            out.append(f" {FG_CYAN}[EDITOR]{RESET} {t.filepath or 'untitled'} ({t.language})")

        gutter_w = max(4, len(str(len(t.lines))) + 1)
        code_w = max(10, editor_w - gutter_w - 3)
        ext = os.path.splitext(t.filepath or "")[1]

        for r in range(body_rows):
            line_idx = t.scroll_top + r
            # Sidebar column
            side_str = ""
            if sidebar_w:
                if r < len(exp_entries):
                    elabel, _ekind, _epayload = exp_entries[r]
                    clipped = _visible_clip(elabel, sidebar_w).ljust(sidebar_w)
                    if r == self.sidebar_cursor and self.sidebar_focused:
                        side_str = f"{REV}{clipped}{RESET}│"
                    elif r == self.sidebar_cursor:
                        side_str = f"{FG_CYAN}{clipped}{RESET}│"
                    else:
                        side_str = f"{clipped}│"
                else:
                    side_str = (" " * sidebar_w) + "│"

            # Editor column
            if line_idx < len(t.lines):
                raw_line = t.lines[line_idx]
                lnum = str(line_idx + 1).rjust(gutter_w)
                if line_idx == t.cursor_row:
                    # Insert visible cursor marker
                    col = min(t.cursor_col, len(raw_line))
                    vis = raw_line[:code_w]
                    if col <= len(vis):
                        before = highlight_line(vis[:col], ext)
                        cur_ch = vis[col] if col < len(vis) else " "
                        after = highlight_line(vis[col + 1 :], ext) if col < len(vis) else ""
                        code_disp = f"{before}{REV}{cur_ch}{RESET}{after}"
                    else:
                        code_disp = highlight_line(vis, ext)
                    ed_str = f"{FG_YELLOW}{BOLD}{lnum}{RESET} │ {code_disp}"
                else:
                    ed_str = f"{FG_GRAY}{lnum}{RESET} │ {highlight_line(raw_line[:code_w], ext)}"
            else:
                ed_str = f"{FG_GRAY}{'~'.rjust(gutter_w)} │{RESET}"

            out.append(side_str + ed_str)

        # 3. VSCode-style Status Bar
        loc = "VFS" if t.source_kind == "vfs" else "PC"
        mod_str = " [Modified]" if t.modified else ""
        left_st = f" {t.title}{mod_str} ({loc}) | Ln {t.cursor_row + 1}, Col {t.cursor_col + 1} | {t.language}"
        right_st = f"{self.status_msg} "
        gap = max(1, cols - len(left_st) - len(right_st))
        status_line = (left_st + (" " * gap) + right_st)[:cols]
        out.append(f"{BG_STATUS}{status_line}{RESET}")

        # 4. Nano 2-row Shortcut Footer
        row1 = [("^S", "Save"), ("^X", "Exit"), ("^B", "Sidebar"), ("^P", "Palette"), ("^F", "Find"), ("^R", "Replace")]
        row2 = [("^Z", "Undo"), ("^Y", "Redo"), ("^K", "CutLine"), ("^U", "Paste"), ("^T", "NextTab"), ("^G", "Help")]
        for ritems in (row1, row2):
            segs = [f"{BG_KEY}{k}{RESET} {lbl:<8}" for k, lbl in ritems]
            out.append(" ".join(segs))

        sys.stdout.write("\n".join(out))
        sys.stdout.flush()


# ---------------- Interactive TUI Loop ----------------
def _prompt_inline(prompt_text):
    _cols, rows = _term_size()
    sys.stdout.write(f"\033[{rows - 2};1H\033[K{BG_STATUS} {prompt_text} {RESET} ")
    sys.stdout.flush()
    try:
        return input()
    except (EOFError, KeyboardInterrupt):
        return None


def _show_help_screen():
    sys.stdout.write("\033[H\033[2J")
    print(
        f"{BOLD}{FG_CYAN}VSCode-Nano Editor Help{RESET}\n"
        "-----------------------------------------\n"
        "File & Tabs:\n"
        "  Ctrl+S / Ctrl+O   Save active tab (Host PC or RFLang VFS)\n"
        "  Ctrl+T            Switch to next open tab\n"
        "  Ctrl+X            Exit editor (prompts if unsaved)\n"
        "VSCode Features:\n"
        "  Ctrl+B            Toggle Explorer sidebar\n"
        "  Ctrl+E            Switch focus between Explorer & Editor\n"
        "  Ctrl+P            Open Command Palette\n"
        "  Ctrl+F / Ctrl+W   Find text (Enter repeats)\n"
        "  Ctrl+R            Find & Replace all\n"
        "Editing & Undo:\n"
        "  Ctrl+Z / Ctrl+Y   Undo / Redo\n"
        "  Ctrl+K / Ctrl+U   Cut line / Paste line\n"
        "  Tab               Insert 4 spaces (or switch Explorer/Editor)\n"
        "  Ctrl+G            Show this help screen\n"
    )
    input("Press Enter to return to editor...")


def _run_palette(ed):
    actions = [
        ("Save File (Ctrl+S)", "save"),
        ("Save As...", "save_as"),
        ("New Untitled Tab", "new_tab"),
        ("Open File...", "open"),
        ("Close Current Tab", "close_tab"),
        ("Next Tab (Ctrl+T)", "next_tab"),
        ("Toggle Explorer Sidebar (Ctrl+B)", "sidebar"),
        ("Find Text (Ctrl+F)", "find"),
        ("Find & Replace (Ctrl+R)", "replace"),
        ("Go to Line...", "goto"),
        ("Help (Ctrl+G)", "help"),
    ]
    sys.stdout.write("\033[H\033[2J")
    print(f"{BOLD}{FG_CYAN}Command Palette{RESET} (Enter number, blank to cancel):")
    for idx, (label, _) in enumerate(actions, 1):
        print(f"  {idx:2d}. {label}")
    choice = input("Select action: ").strip()
    if not choice.isdigit():
        return
    pos = int(choice) - 1
    if not (0 <= pos < len(actions)):
        return
    act = actions[pos][1]
    if act == "save":
        if not ed.save_tab():
            name = _prompt_inline("Save filename:")
            if name:
                ed.save_tab(name.strip())
    elif act == "save_as":
        name = _prompt_inline("Save as filename:")
        if name:
            ed.save_tab(name.strip())
    elif act == "new_tab":
        ed.new_untitled_tab()
    elif act == "open":
        name = _prompt_inline("Open file path:")
        if name:
            ed.open_file(name.strip())
    elif act == "close_tab":
        ed.close_active_tab()
    elif act == "next_tab":
        ed.next_tab()
    elif act == "sidebar":
        ed.sidebar_open = not ed.sidebar_open
    elif act == "find":
        q = _prompt_inline("Find:")
        if q:
            ed.find_next(q)
    elif act == "replace":
        q = _prompt_inline("Find:")
        if q:
            rep = _prompt_inline(f"Replace '{q}' with:")
            if rep is not None:
                ed.replace_all(q, rep)
    elif act == "goto":
        ln = _prompt_inline("Go to line number:")
        if ln and ln.strip().isdigit():
            ed.goto_line(int(ln.strip()))
    elif act == "help":
        _show_help_screen()


def launch_editor(filepaths=None, ctx=None):
    _enable_ansi()
    ed = VSCodeNanoEditor(filepaths=filepaths, ctx=ctx)

    # Alternate screen buffer for clean terminal UX
    sys.stdout.write("\033[?1049h")
    sys.stdout.flush()
    try:
        while True:
            ed.render()
            kind, val = _get_key()

            if kind == "CTRL_X":
                if any(tb.modified for tb in ed.tabs):
                    ans = _prompt_inline("Unsaved changes! Save before exit? (y/n/c):")
                    if ans is None or ans.strip().lower().startswith("c"):
                        ed.status_msg = "Exit cancelled"
                        continue
                    if ans.strip().lower().startswith("y"):
                        for idx, tb in enumerate(ed.tabs):
                            if tb.modified:
                                ed.active_idx = idx
                                if not ed.save_tab():
                                    name = _prompt_inline("Save filename:")
                                    if name:
                                        ed.save_tab(name.strip())
                break

            if kind in ("CTRL_S", "CTRL_O"):
                if not ed.save_tab():
                    name = _prompt_inline("Save filename:")
                    if name:
                        try:
                            ed.save_tab(name.strip())
                        except Exception as e:
                            ed.status_msg = f"Save error: {e}"
                continue

            if kind == "CTRL_B":
                ed.sidebar_open = not ed.sidebar_open
                if not ed.sidebar_open:
                    ed.sidebar_focused = False
                ed.status_msg = "Sidebar shown" if ed.sidebar_open else "Sidebar hidden"
                continue

            if kind == "CTRL_E":
                if ed.sidebar_open:
                    ed.sidebar_focused = not ed.sidebar_focused
                    ed.status_msg = "Focused Explorer" if ed.sidebar_focused else "Focused Editor"
                continue

            if kind == "CTRL_T":
                ed.next_tab()
                continue

            if kind == "CTRL_G":
                _show_help_screen()
                continue

            if kind == "CTRL_P":
                _run_palette(ed)
                continue

            if kind in ("CTRL_F", "CTRL_W"):
                q = _prompt_inline(f"Find [{ed.last_search}]:")
                if q is not None:
                    ed.find_next(q or ed.last_search)
                continue

            if kind == "CTRL_R":
                q = _prompt_inline("Find to replace:")
                if q:
                    rep = _prompt_inline(f"Replace '{q}' with:")
                    if rep is not None:
                        ed.replace_all(q, rep)
                continue

            # Explorer sidebar navigation when focused
            if ed.sidebar_focused and ed.sidebar_open:
                _path, entries = _list_explorer_entries(ed.explorer_host_dir, ed.explorer_vfs_id, ed.ctx)
                if kind == "UP" and entries:
                    ed.sidebar_cursor = (ed.sidebar_cursor - 1) % len(entries)
                elif kind == "DOWN" and entries:
                    ed.sidebar_cursor = (ed.sidebar_cursor + 1) % len(entries)
                elif kind == "ENTER" and entries:
                    _lbl, ekind, payload = entries[ed.sidebar_cursor]
                    if ekind == "host_up" or ekind == "host_dir":
                        ed.explorer_host_dir = payload
                        ed.sidebar_cursor = 0
                    elif ekind == "host_file":
                        ed.open_file(payload)
                        ed.sidebar_focused = False
                    elif ekind == "vfs_up":
                        row = ed.ctx["conn"].execute("SELECT parent_id FROM cmd WHERE id=?", (ed.explorer_vfs_id,)).fetchone()
                        if row and row[0] is not None:
                            ed.explorer_vfs_id = row[0]
                            ed.sidebar_cursor = 0
                    elif ekind in ("vfs_folder", "vfs_vcc"):
                        ed.explorer_vfs_id = payload[0]
                        ed.sidebar_cursor = 0
                    elif ekind == "vfs_file":
                        from db import path_string
                        ed.open_file(path_string(ed.ctx["conn"], payload[0]))
                        ed.sidebar_focused = False
                elif kind in ("ESC", "TAB"):
                    ed.sidebar_focused = False
                continue

            # Editor keys
            if kind == "CTRL_Z":
                ed.status_msg = "Undo" if ed.tab.undo() else "Nothing to undo"
            elif kind == "CTRL_Y":
                ed.status_msg = "Redo" if ed.tab.redo() else "Nothing to redo"
            elif kind == "CTRL_K":
                ed.cut_line()
            elif kind == "CTRL_U":
                ed.paste_line()
            elif kind == "ENTER":
                ed.insert_newline()
            elif kind == "TAB":
                ed.insert_char("    ")
            elif kind == "BACKSPACE":
                ed.backspace()
            elif kind == "DELETE":
                ed.delete_char()
            elif kind in ("UP", "DOWN", "LEFT", "RIGHT", "HOME", "END", "PGUP", "PGDN"):
                ed.move_cursor(kind)
            elif kind == "CHAR" and val:
                ed.insert_char(val)
    finally:
        sys.stdout.write("\033[?1049l")
        sys.stdout.flush()


# ---------------- RFLang Package Entrypoint ----------------
def run(args, stdin, ctx):
    """
    VSCode-Nano terminal editor (installable package).
    Usage: vsnano [file1 file2 ...]  |  code [file1 file2 ...]
    """
    if not sys.stdin.isatty():
        return ("Error: VSCode-Nano requires an interactive terminal (TTY).", False)
    launch_editor(filepaths=args or None, ctx=ctx)
    return ("Exited VSCode-Nano.", True)


def register():
    return {
        "vsnano": run,
        "code": run,
    }
