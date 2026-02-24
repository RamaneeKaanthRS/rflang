# commands/install.py
# Install extra packages into ./extras (supports .py, .kgdr, .rfe)

import os, shutil

def run(args, stdin, ctx):
    if not args:
        return ("Usage: install <filename>", False)

    filename = args[0]
    if not os.path.exists(filename):
        return (f"Error: File '{filename}' not found.", False)

    ext = os.path.splitext(filename)[1].lower()
    supported = [".py", ".kgdr", ".rfe"]  # .c intentionally NOT supported

    if ext not in supported:
        return (f"Error: Unsupported file type '{ext}'. Supported: {', '.join(supported)}", False)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dest_dir = os.path.join(base_dir, "extras")
    os.makedirs(dest_dir, exist_ok=True)

    try:
        dest = os.path.join(dest_dir, os.path.basename(filename))
        shutil.copy2(filename, dest)
        return (f"Installed package {os.path.basename(filename)} (type: {ext})", True)
    except Exception as e:
        return (f"Installation failed: {e}", False)

def register():
    return {"install": run}
