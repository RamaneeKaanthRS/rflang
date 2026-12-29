"""Shared terminal UI utilities (arrow-key selection menus, prompts)."""

import os
import sys

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import termios
    import tty


def _get_nav_key():
    """Read a single navigation keypress: UP, DOWN, ENTER, ESC, or None."""
    if IS_WIN:
        ch = msvcrt.getwch()
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x1b":
            return "ESC"
        if ch in ("\x03",):  # Ctrl+C
            raise KeyboardInterrupt
        if ch in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            if code == "H":
                return "UP"
            if code == "P":
                return "DOWN"
        if ch in ("k", "K"):
            return "UP"
        if ch in ("j", "J"):
            return "DOWN"
        return None

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch == "\x1b":
            nxt = sys.stdin.read(1)
            if nxt == "[":
                nxt2 = sys.stdin.read(1)
                if nxt2 == "A":
                    return "UP"
                if nxt2 == "B":
                    return "DOWN"
            return "ESC"
        if ch in ("k", "K"):
            return "UP"
        if ch in ("j", "J"):
            return "DOWN"
        if ch in ("q", "Q"):
            return "ESC"
        return None
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def select_option(title, options, allow_cancel=True):
    """
    Display an interactive arrow-key selector for `options`.
    `options` is a list of strings or `(label, value)` tuples.
    Returns the chosen `value` (or `None` if cancelled).
    Falls back to numbered input when stdin is not a TTY.
    """
    if not options:
        return None

    normalized = []
    for item in options:
        if isinstance(item, tuple) and len(item) == 2:
            normalized.append(item)
        else:
            normalized.append((str(item), item))

    if not sys.stdin.isatty():
        print(title)
        for idx, (label, _val) in enumerate(normalized, 1):
            print(f"  {idx}. {label}")
        if allow_cancel:
            print("  0. Cancel")
        try:
            choice = input("Select number: ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if allow_cancel and choice in ("0", "", "q", "Q"):
            return None
        if choice.isdigit():
            i = int(choice) - 1
            if 0 <= i < len(normalized):
                return normalized[i][1]
        return None

    idx = 0
    total_lines = len(normalized) + 2  # title + options + hint line

    def render(first=False):
        if not first:
            # Move cursor up to redraw in place
            sys.stdout.write(f"\033[{total_lines}A")
        sys.stdout.write(f"\r\033[K{title}\n")
        for i, (label, _val) in enumerate(normalized):
            if i == idx:
                sys.stdout.write(f"\r\033[K  \033[96m> {label}\033[0m\n")
            else:
                sys.stdout.write(f"\r\033[K    {label}\n")
        hint = "Use ↑/↓ arrows and Enter to select"
        if allow_cancel:
            hint += " (Esc/q to cancel)"
        sys.stdout.write(f"\r\033[K\033[90m{hint}\033[0m\n")
        sys.stdout.flush()

    render(first=True)
    try:
        while True:
            key = _get_nav_key()
            if key == "UP":
                idx = (idx - 1) % len(normalized)
                render()
            elif key == "DOWN":
                idx = (idx + 1) % len(normalized)
                render()
            elif key == "ENTER":
                return normalized[idx][1]
            elif key == "ESC" and allow_cancel:
                return None
    except KeyboardInterrupt:
        return None
