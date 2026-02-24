from db import list_children, path_string
import os, platform

def run(args, stdin, ctx):
    conn = ctx["conn"]
    cwd = ctx["cwd"]

    if not args:
        return ("Usage: list <drives|packages|dir|network> [options]", False)

    # Support both: list dir   and   list/dir
    topic = args[0]
    if "/" in topic:
        _, topic = topic.split("/", 1)

    if topic == "dir":
        children = list_children(conn, cwd)
        path = path_string(conn, cwd)
        rows = [f"[{t}] {n}" for (_id, n, t) in children]
        return (f"Directory: {path}\n" + ("\n".join(rows) if rows else "(empty)"), True)

    if topic == "packages":
        cur = conn.execute("SELECT name, path FROM packages ORDER BY name")
        pkgs = [f"{r[0]} -> {r[1]}" for r in cur.fetchall()]
        return ("\n".join(pkgs) if pkgs else "(no packages)", True)

    if topic == "drives":
        return ("C:\nD:\nE:", True)

    if topic == "network":
        return ("Proto  Local Address        Foreign Address      State        PID\n"
                "TCP    0.0.0.0:0            0.0.0.0:0            LISTENING    0", True)

    return ("Unknown list topic", False)

def clear_cmd(args, stdin, ctx):
    os.system('cls' if platform.system().lower().startswith("win") else 'clear')
    return ("", True)

def register():
    return {
        "list": run,
        "clear": clear_cmd
    }