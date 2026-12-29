# commands/import_cmd.py
# Import files or directories from the real PC into a virtual folder or VCC in RFLang.

import glob
import os

from commands._ui import select_option
from db import (
    get_node_info,
    has_wildcards,
    import_host_path,
    list_all_folders,
    list_all_vccs,
    path_string,
    resolve_path,
)

USAGE = (
    "Usage:\n"
    "  import <host_path|pattern>                  Choose Folder or VCC interactively\n"
    "  import <host_path|pattern> -folder [path]   Import into a virtual folder (arrow-key menu if path omitted)\n"
    "  import <host_path|pattern> -vcc [name]      Import into a Virtual Computer Copy (lists all VCCs)"
)


def _parse_args(args):
    if not args:
        return None, None, None, f"Argument error: Missing source path from real PC.\n{USAGE}"

    host_path = None
    mode = None
    target = None
    i = 0
    while i < len(args):
        tok = args[i]
        if tok in ("-folder", "-f", "--folder"):
            if mode is not None:
                return None, None, None, "Argument error: Specify only one destination mode (-folder or -vcc)."
            mode = "folder"
            if i + 1 < len(args) and not args[i + 1].startswith("-"):
                target = args[i + 1]
                i += 2
            else:
                i += 1
        elif tok in ("-vcc", "--vcc"):
            if mode is not None:
                return None, None, None, "Argument error: Specify only one destination mode (-folder or -vcc)."
            mode = "vcc"
            if i + 1 < len(args) and not args[i + 1].startswith("-"):
                target = args[i + 1]
                i += 2
            else:
                i += 1
        elif tok.startswith("-"):
            return None, None, None, f"Argument error: Unknown option '{tok}'.\n{USAGE}"
        else:
            if host_path is None:
                host_path = tok
            elif mode is not None and target is None:
                target = tok
            else:
                return None, None, None, f"Argument error: Unexpected argument '{tok}'.\n{USAGE}"
            i += 1

    if not host_path:
        return None, None, None, f"Argument error: Missing source path from real PC.\n{USAGE}"

    return host_path, mode, target, None


def _choose_folder(conn, cwd, explicit_target, case_sensitive=True):
    if explicit_target is not None:
        node_id = resolve_path(conn, cwd, explicit_target, case_sensitive=case_sensitive)
        if node_id is None:
            return None, f"Error: Virtual folder '{explicit_target}' not found."
        info = get_node_info(conn, node_id)
        if not info or info[3] not in ("folder", "vcc"):
            return None, f"Error: '{explicit_target}' is not a folder."
        return node_id, None

    folders = list_all_folders(conn)
    if not folders:
        return None, "Error: No folders available in RFLang."

    options = []
    for fid, _name, fpath in folders:
        label = f"{fpath} (current)" if fid == cwd else fpath
        options.append((label, fid))

    selected_id = select_option("Select destination folder:", options)
    if selected_id is None:
        return None, "Import cancelled."
    return selected_id, None


def _choose_vcc(conn, cwd, explicit_target, case_sensitive=True):
    vccs = list_all_vccs(conn)
    if not vccs:
        return None, "No VCCs available in RFLang. Create one first using: define -vcc <name>"

    if explicit_target is not None:
        resolved = resolve_path(conn, cwd, explicit_target, case_sensitive=case_sensitive)
        if resolved is not None:
            info = get_node_info(conn, resolved)
            if info and info[3] == "vcc":
                return resolved, None
        matches = [v for v in vccs if v[1] == explicit_target or v[2] == explicit_target]
        if len(matches) == 1:
            return matches[0][0], None
        if len(matches) > 1:
            options = [(f"{name} ({vpath})", vid) for vid, name, vpath in matches]
            selected_id = select_option(f"Multiple VCCs named '{explicit_target}'. Select one:", options)
            if selected_id is None:
                return None, "Import cancelled."
            return selected_id, None
        available = ", ".join(f"{name} ({vpath})" for _vid, name, vpath in vccs)
        return None, f"Error: VCC '{explicit_target}' not found. Available VCCs: {available}"

    print("Available VCCs in RFLang:")
    for _vid, name, vpath in vccs:
        print(f"  - {name} ({vpath})")
    options = [(f"{name} ({vpath})", vid) for vid, name, vpath in vccs]
    selected_id = select_option("Select target VCC:", options)
    if selected_id is None:
        return None, "Import cancelled."
    return selected_id, None


def run(args, stdin, ctx):
    host_path, mode, target, err = _parse_args(args)
    if err:
        return (err, False)

    wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    expanded = os.path.abspath(os.path.expanduser(host_path))

    if wildcard_on and has_wildcards(host_path):
        source_paths = sorted(glob.glob(expanded))
        if not source_paths:
            return (f"Error: No files or folders on PC matched pattern '{host_path}'.", False)
    else:
        if not os.path.exists(expanded):
            return (f"Error: Source path '{host_path}' was not found on your PC.", False)
        source_paths = [expanded]

    conn = ctx["conn"]
    cwd = ctx["cwd"]

    if mode is None:
        label_src = host_path if len(source_paths) > 1 else os.path.basename(source_paths[0])
        mode = select_option(
            f"Import '{label_src}' into:",
            [
                ("Folder (select from virtual folders)", "folder"),
                ("VCC (select from available Virtual Computer Copies)", "vcc"),
            ],
        )
        if mode is None:
            return ("Import cancelled.", False)

    if mode == "folder":
        dest_id, dest_err = _choose_folder(conn, cwd, target, case_sensitive=case_sensitive)
    else:
        dest_id, dest_err = _choose_vcc(conn, cwd, target, case_sensitive=case_sensitive)

    if dest_err:
        return (dest_err, False)

    total_files = 0
    total_folders = 0
    try:
        for sp in source_paths:
            f_cnt, d_cnt = import_host_path(conn, sp, dest_id)
            total_files += f_cnt
            total_folders += d_cnt
    except Exception as e:
        return (f"Import failed: {e}", False)

    dest_path = path_string(conn, dest_id)
    dest_kind = "VCC" if mode == "vcc" else "folder"
    return (
        f"Imported {total_files} file(s) and {total_folders} folder(s) into {dest_kind} '{dest_path}'.",
        True,
    )


def register():
    return {"import": run}
