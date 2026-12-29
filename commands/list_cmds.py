import os
import platform

from db import (
    get_enclosing_vcc,
    has_wildcards,
    list_all_vccs,
    list_children,
    match_children,
    path_string,
)


def run(args, stdin, ctx):
    conn = ctx["conn"]
    cwd = ctx["cwd"]

    if not args:
        return (
            "Argument error: Missing target for 'list'.\n"
            "Usage: list <dir [pattern]|vcc|packages|drives|network|vars>",
            False,
        )

    topic = args[0]
    rest = args[1:]
    if "/" in topic:
        prefix, sub = topic.split("/", 1)
        if prefix != "list" or not sub:
            return (
                f"Argument error: Invalid syntax '{args[0]}'.\n"
                "Usage: list <dir [pattern]|vcc|packages|drives|network|vars>",
                False,
            )
        topic = sub

    topic_norm = topic.lstrip("-").lower()

    if topic_norm == "dir":
        if len(rest) > 1:
            return ("Argument error: 'list dir' accepts at most 1 wildcard filter pattern.", False)
        case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
        wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"
        if rest:
            pat = rest[0]
            if wildcard_on and has_wildcards(pat):
                children = match_children(conn, cwd, pat, case_sensitive=case_sensitive)
            else:
                children = [c for c in list_children(conn, cwd) if c[1] == pat]
        else:
            children = list_children(conn, cwd)

        path = path_string(conn, cwd)
        vcc_info = get_enclosing_vcc(conn, cwd)
        header = f"Directory: {path}"
        if vcc_info:
            header += f" [Inside VCC: {vcc_info[1]}]"
        rows = [f"[{t}] {n}" for (_id, n, t) in children]
        return (f"{header}\n" + ("\n".join(rows) if rows else "(empty)"), True)

    if topic_norm in ("vcc", "vccs"):
        if rest:
            return ("Argument error: 'list vcc' does not accept extra arguments.", False)
        vccs = list_all_vccs(conn)
        if not vccs:
            return ("No Virtual Computer Copies (VCC) found. Create one with: define -vcc <name>", True)
        lines = [f"[vcc] {name}  ({vpath})" for (_vid, name, vpath) in vccs]
        return ("Virtual Computer Copies (VCC):\n" + "\n".join(lines), True)

    if topic_norm == "packages":
        cur = conn.execute("SELECT name, path FROM packages ORDER BY name")
        pkgs = [f"{r[0]} -> {r[1]}" for r in cur.fetchall()]
        return ("\n".join(pkgs) if pkgs else "(no packages installed)", True)

    if topic_norm == "vars":
        lines = []
        for k, v in sorted(ctx.get("vars", {}).items()):
            lines.append(f"[var] {k} = {v}")
        for k, fn in sorted(ctx.get("functions", {}).items()):
            lines.append(f"[func] {k}({', '.join(fn['params'])}) -> {fn['body']}")
        return ("\n".join(lines) if lines else "(no variables or functions defined)", True)

    if topic_norm == "drives":
        if rest:
            return ("Argument error: 'list drives' does not accept extra arguments.", False)
        return ("C:\nD:\nE:", True)

    if topic_norm == "network":
        return (
            "Proto  Local Address        Foreign Address      State        PID\n"
            "TCP    0.0.0.0:0            0.0.0.0:0            LISTENING    0",
            True,
        )

    return (
        f"Argument error: Unknown list target '{topic}'.\n"
        "Valid targets: dir, vcc, packages, vars, drives, network",
        False,
    )


def clear_cmd(args, stdin, ctx):
    if args:
        return ("Argument error: 'clear' does not accept arguments.", False)
    os.system("cls" if platform.system().lower().startswith("win") else "clear")
    return ("", True)


def register():
    return {
        "list": run,
        "clear": clear_cmd,
    }
