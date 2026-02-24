# commands/load.py
# Radiant Internal Command: load
# Loads and executes .kgdr and .rfe files inside Radiant

import os

def run(args, stdin, ctx):
    if not args:
        return ("Usage: load <filename>", False)

    filename = args[0]

    if not os.path.exists(filename):
        return (f"Error: File '{filename}' not found.", False)

    # Read file contents
    try:
        with open(filename, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return (f"Error reading file: {e}", False)

    # Check extension
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".kgdr", ".rfe"):
        return (f"Unsupported file type: {ext}", False)

    # Simulate execution: feed content back into Radiant interpreter
    # Here we assume ctx["exec_line"] exists to run a line inside Radiant
    lines = content.splitlines()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):  # ignore empty or comment
            continue
        if "exec_line" in ctx and callable(ctx["exec_line"]):
            ctx["exec_line"](line)
        else:
            print(f"[LOAD] {line}")  # fallback: just print what would run

    return (f"Loaded {filename} successfully.", True)


def register():
    return {"load": run}
