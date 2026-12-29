# extendable_packages/unive.py
# Universal in-terminal text editor for Radiant (no external modules)
# - Works on Windows, macOS, Linux (msvcrt/termios fallbacks)
# - Syntax highlighting via simple regex + ANSI codes (from scratch)
# - Status bar (line/total, size, modified flag). Optionally shows custom status.

import os, sys, re

# --------- Portable key input (no external deps) ----------
IS_WIN = (os.name == "nt")
if IS_WIN:
    import msvcrt
else:
    import tty, termios

CTRL_S = 19
CTRL_X = 24
CTRL_G = 7
ENTER  = 10   # \n
BACKSP = 127  # DEL
ESC    = 27

def _get_key():
    """
    Returns a tuple (kind, val)
      kind in {"CHAR","UP","DOWN","LEFT","RIGHT","ENTER","BACKSPACE","CTRL_S","CTRL_X","CTRL_G","ESC"}
      val  is the literal character when kind == "CHAR"
    """
    if IS_WIN:
        ch = msvcrt.getwch()
        # Control keys
        if ch == '\x13': return ("CTRL_S", None)  # Ctrl+S
        if ch == '\x18': return ("CTRL_X", None)  # Ctrl+X
        if ch == '\x07': return ("CTRL_G", None)  # Ctrl+G
        if ch == '\r':   return ("ENTER",  None)
        if ch == '\x08': return ("BACKSPACE", None)
        if ch == '\x1b': return ("ESC", None)
        if ch in ('\x00', '\xe0'):
            k = msvcrt.getwch()
            if   k == 'H': return ("UP", None)
            elif k == 'P': return ("DOWN", None)
            elif k == 'K': return ("LEFT", None)
            elif k == 'M': return ("RIGHT", None)
            else: return ("ESC", None)
        # Printable
        return ("CHAR", ch)
    else:
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        c = ord(ch)
        if   c == CTRL_S: return ("CTRL_S", None)
        elif c == CTRL_X: return ("CTRL_X", None)
        elif c == CTRL_G: return ("CTRL_G", None)
        elif c == ENTER:  return ("ENTER",  None)
        elif c == BACKSP: return ("BACKSPACE", None)
        elif c == ESC:
            # Arrow seq: ESC [ A/B/C/D
            # Consume more if present (non-blocking attempt)
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                nxt = sys.stdin.read(1)
                if nxt == '[':
                    nxt2 = sys.stdin.read(1)
                    if   nxt2 == 'A': return ("UP", None)
                    elif nxt2 == 'B': return ("DOWN", None)
                    elif nxt2 == 'C': return ("RIGHT", None)
                    elif nxt2 == 'D': return ("LEFT", None)
                return ("ESC", None)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
        else:
            return ("CHAR", ch)

# --------- ANSI color (enable on Windows 10+) ----------
def _enable_ansi_on_windows():
    if not IS_WIN:
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        mode = ctypes.c_uint32(mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        kernel32.SetConsoleMode(handle, mode)
    except Exception:
        pass

RESET = "\033[0m"
COLORS = {
    "keyword": "\033[94m",   # blue
    "string":  "\033[92m",   # green
    "number":  "\033[93m",   # yellow
    "comment": "\033[90m",   # grey
}

# --------- Syntax highlighting (from scratch) ----------
KW = r"\b(if|else|elif|for|while|return|yield|break|continue|function|class|import|from|as|def|try|except|finally|with|lambda|and|or|not|True|False|None|var|let|const|echo|set|goto|do|then|fi|esac|case|select|in|end|BEGIN|END|SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|JOIN|ON|AS)\b"
STR = r"(\"[^\"\\]*(?:\\.[^\"\\]*)*\"|'[^'\\]*(?:\\.[^'\\]*)*')"
NUM = r"\b(?:0x[0-9A-Fa-f]+|\d+\.\d+|\d+)\b"

def _comment_prefixes_for_ext(ext):
    ext = ext.lower()
    # primary comment tokens per family
    if ext in (".py", ".sh", ".bash", ".rb", ".ps1"):    return ("#",)
    if ext in (".js", ".ts", ".c", ".h", ".cpp", ".java"): return ("//",)
    if ext in (".sql",):                                  return ("--",)
    if ext in (".bat", ".cmd"):                           return ("REM", "::")
    if ext in (".html", ".xml"):                          return ("<!--",)
    return ("#", "//", "--", "REM", "::")  # fallback mix

def highlight_line(line, ext):
    # HTML/XML block comment: keep simple—treat full line as comment if it contains <!--
    if "<!--" in line:  # simplistic block handling
        return COLORS["comment"] + line + RESET

    # Whole-line comments
    prefixes = _comment_prefixes_for_ext(ext)
    stripped = line.lstrip()
    for p in prefixes:
        if stripped.startswith(p):
            return COLORS["comment"] + line + RESET

    # Inline '//' or '--' comments (keep basic)
    for tok in ("//", "--"):
        if tok in line:
            before, after = line.split(tok, 1)
            line = before + COLORS["comment"] + tok + after + RESET
            break

    # Strings first (protect with placeholders)
    slots = []
    def _str_sub(m):
        slots.append(m.group(0))
        return f"\x00{len(slots)-1}\x00"
    tmp = re.sub(STR, _str_sub, line)

    # Numbers
    tmp = re.sub(NUM, lambda m: COLORS["number"] + m.group(0) + RESET, tmp)
    # Keywords
    tmp = re.sub(KW,  lambda m: COLORS["keyword"] + m.group(0) + RESET, tmp)

    # Put strings back highlighted
    def _restore(match):
        idx = int(match.group(1))
        return COLORS["string"] + slots[idx] + RESET
    out = re.sub(r"\x00(\d+)\x00", _restore, tmp)

    return out

# --------- Status bar (internal; uses only stdlib) ----------
def _status_bar(text, final=False):
    sys.stdout.write("\r\033[K")        # clear current line
    sys.stdout.write(f"[STATUS] {text}")
    sys.stdout.flush()
    if final:
        sys.stdout.write("\n")

# --------- Editor ----------
HELP = (
"Radiant Universal Editor (unive)\n"
"--------------------------------\n"
"Ctrl+S Save | Ctrl+X Exit | Ctrl+G Help\n"
"Arrows Move | Enter New line | Backspace Delete\n"
)

def _clear_screen():
    os.system('cls' if IS_WIN else 'clear')

def _file_ext(path):
    return os.path.splitext(path)[1].lower()

def unive_edit(filepath):
    _enable_ansi_on_windows()

    # Load file
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
    else:
        lines = [""]

    cursor = 0
    col = 0
    modified = False
    ext = _file_ext(filepath)

    def clamp():
        nonlocal cursor, col
        cursor = max(0, min(cursor, len(lines)-1))
        col = max(0, min(col, len(lines[cursor])))

    def redraw(extra_status=None):
        _clear_screen()
        print(f"--- Editing: {filepath} ---")
        for i, line in enumerate(lines):
            prefix = ">" if i == cursor else " "
            print(f"{prefix} {highlight_line(line, ext)}")
        size = sum(len(s) for s in lines)
        mod  = "*" if modified else ""
        # bottom controls
        print("\n[Ctrl+S Save] [Ctrl+X Exit] [Ctrl+G Help]")
        # status bar (always shown; add extra when provided)
        base = f"Line {cursor+1}/{len(lines)}  Col {col+1}  Size {size}B {mod}"
        _status_bar(extra_status or base, final=True)

    def save_now():
        nonlocal modified
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        modified = False
        redraw("Saved ✅")

    redraw()

    while True:
        kind, val = _get_key()

        if kind == "CTRL_S":
            save_now()
            continue
        if kind == "CTRL_X":
            if modified:
                _status_bar("Unsaved changes! Press Ctrl+X again to force exit, or Ctrl+S to save.", final=True)
                # consume next key
                k2, _ = _get_key()
                if k2 == "CTRL_X":
                    break
                else:
                    redraw()
                    continue
            break
        if kind == "CTRL_G":
            _clear_screen()
            print(HELP)
            input("\nPress Enter to return...")
            redraw()
            continue

        if kind == "ENTER":
            current = lines[cursor]
            left, right = current[:col], current[col:]
            lines[cursor] = left
            lines.insert(cursor+1, right)
            cursor += 1
            col = 0
            modified = True
            redraw()
            continue

        if kind == "BACKSPACE":
            if col > 0:
                current = lines[cursor]
                lines[cursor] = current[:col-1] + current[col:]
                col -= 1
            else:
                if cursor > 0:
                    prev_len = len(lines[cursor-1])
                    lines[cursor-1] += lines[cursor]
                    lines.pop(cursor)
                    cursor -= 1
                    col = prev_len
            modified = True
            clamp()
            redraw()
            continue

        if kind == "UP":
            cursor -= 1
            clamp()
            redraw()
            continue
        if kind == "DOWN":
            cursor += 1
            clamp()
            redraw()
            continue
        if kind == "LEFT":
            col -= 1
            if col < 0 and cursor > 0:
                cursor -= 1
                col = len(lines[cursor])
            clamp()
            redraw()
            continue
        if kind == "RIGHT":
            col += 1
            if col > len(lines[cursor]) and cursor < len(lines)-1:
                cursor += 1
                col = 0
            clamp()
            redraw()
            continue

        if kind == "CHAR" and val:
            ch = val
            # Normalize CR on Windows when needed
            if ch == '\r':
                kind = "ENTER"
            else:
                current = lines[cursor]
                lines[cursor] = current[:col] + ch + current[col:]
                col += 1
                modified = True
                redraw()
                continue

    _clear_screen()
    print("Exited unive")

# --------- Radiant entrypoints ----------
def run(args, stdin, ctx):
    if not args:
        return ("Usage: unive <filename>", False)
    path = args[0]
    unive_edit(path)
    return ("", True)

def register():
    return {"unive": run}
