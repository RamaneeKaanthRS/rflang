# extras/uninstall_cmd.py
import os

BUILTINS = {"list", "move", "mkd", "rmd", "copy", "cut", "del", "rename", "echo",
            "systeminfo", "ipcfg", "request", "tracert", "dnsqerry", "netsh",
            "scandsk", "format", "clear", "exit", "help"}

def run(args, stdin, ctx):
    if not args:
        return ("Usage: uninstall <module>", False)

    target = args[0]
    if target in BUILTINS:
        return (f"Error: '{target}' is a built-in command and cannot be uninstalled.", False)

    conn = ctx["conn"]
    cur = conn.execute("SELECT path FROM packages WHERE name=?", (target,))
    row = cur.fetchone()
    if not row:
        return (f"Module '{target}' is not installed.", False)

    path = row[0]
    if os.path.exists(path):
        os.remove(path)
    conn.execute("DELETE FROM packages WHERE name=?", (target,))
    conn.commit()
    return (f"Module '{target}' has been uninstalled.", True)

def register():
    return {"uninstall": run}
