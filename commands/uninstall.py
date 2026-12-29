import os

BUILTINS = {
    "list", "move", "mkd", "rmd", "copy", "cut", "del", "rename", "echo",
    "systeminfo", "ipcfg", "request", "tracert", "dnsqerry", "netsh",
    "scandsk", "format", "clear", "exit", "help", "define", "load", "run",
    "install", "uninstall", "access", "allow", "import", "calc",
}


def run(args, stdin, ctx):
    if len(args) != 1:
        return (
            f"Argument error: 'uninstall' expects 1 package name, got {len(args)}.\n"
            "Usage: uninstall <package>",
            False,
        )

    target = args[0]
    builtins = ctx.get("builtins", BUILTINS)
    if target in builtins or target in BUILTINS:
        return (f"Error: '{target}' is a built-in command and cannot be uninstalled.", False)

    conn = ctx["conn"]
    cur = conn.execute("SELECT id, path FROM packages WHERE name=? OR name=?", (target, f"{target}.py"))
    row = cur.fetchone()
    if not row:
        return (f"Error: Package '{target}' is not installed.", False)

    pkg_id, path = row
    if path and os.path.exists(path):
        os.remove(path)
    with conn:
        conn.execute("DELETE FROM registry WHERE package_id=?", (pkg_id,))
        conn.execute("DELETE FROM packages WHERE id=?", (pkg_id,))
    return (f"Package '{target}' has been uninstalled.", True)


def register():
    return {"uninstall": run}
