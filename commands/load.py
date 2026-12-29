# commands/load.py
# Radiant Internal Command: load
# Loads and executes .rfe files inside Radiant

import os

from db import find_child, read_file_content, resolve_path


def run(args, stdin, ctx):
    if len(args) != 1:
        return (
            f"Argument error: 'load' expects exactly 1 argument (<filename.rfe>), got {len(args)}.\n"
            "Usage: load <filename.rfe>",
            False,
        )

    filename = args[0]
    ext = os.path.splitext(filename)[1].lower()
    if ext != ".rfe":
        if ext == ".kgdr":
            return ("Error: '.kgdr' files are no longer supported. Only '.rfe' files are supported.", False)
        return (f"Error: Unsupported file type '{ext or '(none)'}'. Only '.rfe' files are supported.", False)

    content = None
    source_path = None
    candidates = [filename]
    if not os.path.isabs(filename):
        candidates.append(os.path.abspath(filename))
        if ctx.get("base_dir"):
            candidates.append(os.path.join(ctx["base_dir"], filename))

    for candidate in candidates:
        if os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as f:
                    content = f.read()
                source_path = candidate
                break
            except Exception as e:
                return (f"Error reading '{candidate}': {e}", False)

    if content is None:
        conn = ctx["conn"]
        node_id = resolve_path(conn, ctx["cwd"], filename)
        if node_id is None:
            child = find_child(conn, ctx["cwd"], filename)
            if child and child[1] == "file":
                node_id = child[0]
        if node_id is not None:
            row = conn.execute("SELECT type FROM cmd WHERE id=?", (node_id,)).fetchone()
            if row and row[0] == "file":
                content = read_file_content(conn, node_id)
                source_path = f"vfs:{filename}"

    if content is None:
        return (f"Error: File '{filename}' not found on PC or in virtual directory.", False)

    outputs = []
    for line_num, line in enumerate(content.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "exec_line" in ctx and callable(ctx["exec_line"]):
            out, ok = ctx["exec_line"](line, print_output=False)
            if out:
                outputs.append(out)
            if not ok:
                outputs.append(f"Error loading '{source_path}' at line {line_num}: '{line}' failed.")
                return ("\n".join(outputs), False)
        else:
            outputs.append(f"[LOAD] {line}")

    outputs.append(f"Loaded '{source_path}' successfully.")
    return ("\n".join(outputs), True)


def register():
    return {"load": run}
