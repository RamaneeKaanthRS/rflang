# commands/install.py
# Install packages (.py) or scripts (.rfe) into Radiant

import datetime
import importlib.util
import os
import shutil


def _list_available(base_dir):
    ext_dir = os.path.join(base_dir, "extendable_packages")
    if not os.path.isdir(ext_dir):
        return ("No extendable_packages directory found.", True)
    items = sorted(f for f in os.listdir(ext_dir) if f.endswith((".py", ".rfe")) and not f.startswith("_"))
    if not items:
        return ("No installable packages found in extendable_packages/.", True)
    lines = ["Installable packages in extendable_packages/:"]
    for item in items:
        lines.append(f"  {item}  (install extendable_packages/{item})")
    return ("\n".join(lines), True)


def run(args, stdin, ctx):
    if len(args) != 1:
        return (
            f"Argument error: 'install' expects exactly 1 file argument, got {len(args)}.\n"
            "Usage: install <file.py | file.rfe | -list>",
            False,
        )

    base_dir = ctx.get("base_dir") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    filename = args[0]

    if filename in ("-list", "--list"):
        return _list_available(base_dir)

    if not os.path.isfile(filename):
        # Also resolve from extendable_packages/ automatically
        candidates = [
            os.path.join(base_dir, filename),
            os.path.join(base_dir, "extendable_packages", filename),
        ]
        if not os.path.splitext(filename)[1]:
            candidates.append(os.path.join(base_dir, "extendable_packages", f"{filename}.py"))
        resolved = next((c for c in candidates if os.path.isfile(c)), None)
        if not resolved:
            return (f"Error: File '{filename}' not found (checked current directory and extendable_packages/).", False)
        filename = resolved

    ext = os.path.splitext(filename)[1].lower()
    supported = [".py", ".rfe"]

    if ext not in supported:
        if ext == ".kgdr":
            return ("Error: '.kgdr' files are no longer supported. Supported types: .py, .rfe", False)
        return (f"Error: Unsupported file type '{ext or '(none)'}'. Supported: {', '.join(supported)}", False)

    basename = os.path.basename(filename)

    if ext == ".py":
        dest_dir = ctx.get("pkg_dir") or os.path.join(base_dir, "pkg")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, basename)
        try:
            if os.path.abspath(filename) != os.path.abspath(dest):
                shutil.copy2(filename, dest)
            # Load immediately into dispatch if it exposes register()
            spec = importlib.util.spec_from_file_location(f"dyn_pkg_{basename[:-3]}", dest)
            loaded_cmds = []
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "register"):
                    new_cmds = mod.register()
                    ctx["dispatch"].update(new_cmds)
                    loaded_cmds = sorted(new_cmds.keys())

            conn = ctx.get("conn")
            if conn is not None:
                with conn:
                    existing = conn.execute("SELECT id FROM packages WHERE name=?", (basename,)).fetchone()
                    if existing:
                        conn.execute("UPDATE packages SET path=? WHERE id=?", (dest, existing[0]))
                        pkg_id = existing[0]
                    else:
                        conn.execute(
                            "INSERT INTO packages(name, path, description) VALUES (?, ?, ?)",
                            (basename, dest, "installed package"),
                        )
                        pkg_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                    conn.execute(
                        "INSERT INTO registry(package_id, install_date, version, description) VALUES (?, ?, ?, ?)",
                        (pkg_id, datetime.datetime.now().isoformat(), "1.0", "installed"),
                    )

            extra = f" Commands registered: {', '.join(loaded_cmds)}" if loaded_cmds else ""
            return (f"Installed package '{basename}' into pkg/.{extra}", True)
        except Exception as e:
            return (f"Installation failed: {e}", False)

    # .rfe script
    dest_dir = os.path.join(base_dir, "extendable_packages")
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, basename)
    try:
        if os.path.abspath(filename) != os.path.abspath(dest):
            shutil.copy2(filename, dest)
        return (f"Installed script '{basename}' into extendable_packages/.", True)
    except Exception as e:
        return (f"Installation failed: {e}", False)


def register():
    return {"install": run}
