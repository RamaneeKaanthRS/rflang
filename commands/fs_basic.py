import os
import sys

from db import (
    clone_node,
    create_file_record,
    delete_node_recursive,
    ensure_child,
    find_child,
    get_node_info,
    get_root_id,
    has_wildcards,
    list_children,
    match_children,
    read_file_content,
    resolve_path,
)

status_bar = lambda msg, final=False: print(f"\r{msg}{' ' * 10}", end="\n" if final else "")


def copy_file(src, dst):
    try:
        size = os.path.getsize(src)
        copied = 0
        with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
            while True:
                chunk = fsrc.read(8192)
                if not chunk:
                    break
                fdst.write(chunk)
                copied += len(chunk)
                percent = int((copied / size) * 100) if size else 100
                status_bar(f"Copying {src} -> {dst} ... {percent}%")
        status_bar(f"Copy completed: {src} -> {dst}", final=True)
        return True
    except Exception as e:
        status_bar(f"Error: {e}", final=True)
        return False


def _confirm_wildcard_delete(ctx, target_desc):
    if ctx.get("settings", {}).get("confirm_delete", "off") != "on":
        return True
    if not sys.stdin.isatty():
        return True
    ans = input(f"Confirm delete {target_desc}? (y/N): ").strip().lower()
    return ans in ("y", "yes")


def cmd_move(args, stdin, ctx):
    if len(args) != 1:
        return ("Argument error: 'move' expects exactly 1 path.\nUsage: move <path>", False)
    conn = ctx["conn"]
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"

    raw_path = args[0]
    if raw_path == "~":
        raw_path = ctx.get("settings", {}).get("home_path", "/")

    if wildcard_on and has_wildcards(raw_path) and "/" not in raw_path and "\\" not in raw_path:
        matches = match_children(conn, ctx["cwd"], raw_path, types=("folder", "vcc"), case_sensitive=case_sensitive)
        if not matches:
            return (f"Error: No folder or VCC matching '{raw_path}'.", False)
        if len(matches) > 1:
            names = ", ".join(m[1] for m in matches)
            return (f"Argument error: Ambiguous pattern '{raw_path}' matched multiple directories: {names}", False)
        ctx["cwd"] = matches[0][0]
        return ("", True)

    target = resolve_path(conn, ctx["cwd"], raw_path, case_sensitive=case_sensitive)
    if target is None:
        return (f"Error: Path '{args[0]}' not found.", False)
    info = get_node_info(conn, target)
    if info and info[3] == "file":
        return (f"Error: '{args[0]}' is a file, not a directory or VCC.", False)
    ctx["cwd"] = target
    return ("", True)


def cmd_mkd(args, stdin, ctx):
    if len(args) != 1:
        return ("Argument error: 'mkd' expects exactly 1 folder name.\nUsage: mkd <foldername>", False)
    name = args[0].strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        return (f"Argument error: Invalid folder name '{name}'.", False)
    conn = ctx["conn"]
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    existing = find_child(conn, ctx["cwd"], name, case_sensitive=case_sensitive)
    if existing:
        return (f"Error: '{name}' ({existing[1]}) already exists in this directory.", False)
    ensure_child(conn, ctx["cwd"], name, "folder")
    return (f"Folder '{name}' created.", True)


def cmd_rmd(args, stdin, ctx):
    if len(args) != 1:
        return ("Argument error: 'rmd' expects 1 folder/VCC name or wildcard.\nUsage: rmd <name|pattern>", False)
    conn = ctx["conn"]
    target = args[0]
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"

    if wildcard_on and has_wildcards(target):
        matches = match_children(conn, ctx["cwd"], target, types=("folder", "vcc"), case_sensitive=case_sensitive)
        if not matches:
            return (f"Error: No folders or VCCs matching '{target}'.", False)
        if not _confirm_wildcard_delete(ctx, f"{len(matches)} folder(s)/VCC(s) matching '{target}'"):
            return ("Delete cancelled.", False)
        for nid, _name, _ntype in matches:
            delete_node_recursive(conn, nid)
        return (f"Removed {len(matches)} folder(s)/VCC(s): {', '.join(m[1] for m in matches)}.", True)

    child = find_child(conn, ctx["cwd"], target, case_sensitive=case_sensitive)
    if not child:
        return (f"Error: Folder or VCC '{target}' not found.", False)
    if child[1] == "file":
        return (f"Error: '{target}' is a file. Use 'del {target}' to delete files.", False)

    try:
        delete_node_recursive(conn, child[0])
        label = "VCC" if child[1] == "vcc" else "Folder"
        return (f"{label} '{target}' removed.", True)
    except Exception as e:
        return (f"Error removing '{target}': {e}", False)


def _resolve_clipboard_matches(conn, cwd, pattern, wildcard_on, case_sensitive):
    if wildcard_on and has_wildcards(pattern):
        matches = match_children(conn, cwd, pattern, case_sensitive=case_sensitive)
        return [(nid, name, ntype) for nid, name, ntype in matches]
    child = find_child(conn, cwd, pattern, case_sensitive=case_sensitive)
    if not child:
        return []
    info = get_node_info(conn, child[0])
    return [(child[0], info[2], child[1])]


def _transfer_to_destination(args, ctx, move_source=False):
    conn = ctx["conn"]
    cwd = ctx["cwd"]
    cmd_name = "cut" if move_source else "copy"
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"
    overwrite = ctx.get("settings", {}).get("overwrite", "on") == "on"

    if not args:
        return (
            f"Argument error: Missing arguments for '{cmd_name}'.\n"
            f"Usage:\n"
            f"  {cmd_name} <item|pattern>                Put matching item(s) in clipboard for 'paste'\n"
            f"  {cmd_name} <source> <destination>        {'Move' if move_source else 'Copy'} directly to destination\n"
            f"  {cmd_name} -s <file> > <destination>     {'Move' if move_source else 'Copy'} file to destination\n"
            f"  {cmd_name} -all > <destination>          {'Move' if move_source else 'Copy'} all file names/items to destination",
            False,
        )

    # Clipboard mode: single positional argument (not -all / -s / >)
    if len(args) == 1 and args[0] not in ("-all", "-s", ">"):
        pattern = args[0].strip('"')
        matches = _resolve_clipboard_matches(conn, cwd, pattern, wildcard_on, case_sensitive)
        if not matches:
            return (f"Error: '{pattern}' not found in current directory.", False)
        ctx["clipboard"] = {
            "mode": "cut" if move_source else "copy",
            "items": [{"id": nid, "name": name, "type": ntype, "parent_id": cwd} for nid, name, ntype in matches],
        }
        names = ", ".join(m[1] for m in matches)
        action_word = "Cut" if move_source else "Copied"
        return (f"{action_word} {len(matches)} item(s) to clipboard ({names}). Use 'paste' to paste.", True)

    specific = None
    copy_all = False
    dest = None
    i = 0
    while i < len(args):
        t = args[i]
        if t == "-all":
            copy_all = True
            i += 1
        elif t == "-s":
            if i + 1 >= len(args) or args[i + 1] in (">", "-all"):
                return (f"Argument error: Missing filename after '-s'.\nUsage: {cmd_name} -s <file> > <destination>", False)
            specific = args[i + 1].strip('"')
            i += 2
        elif t == ">":
            if i + 1 >= len(args):
                return (f"Argument error: Missing destination after '>'.\nUsage: {cmd_name} -s <file> > <destination>", False)
            dest = args[i + 1].strip('"')
            i += 2
        else:
            if specific is None and not copy_all:
                specific = t.strip('"')
            elif dest is None:
                dest = t.strip('"')
            else:
                return (f"Argument error: Unexpected argument '{t}'.", False)
            i += 1

    if copy_all and specific:
        return ("Argument error: Cannot combine '-all' and a specific source file.", False)
    if not copy_all and not specific:
        return ("Argument error: Specify a source file with '-s <file>' or use '-all'.", False)
    if dest is None:
        return ("Argument error: Missing destination (use '> <destination>' or pass '<destination>').", False)

    if copy_all:
        items = [(nid, n) for (nid, n, t) in list_children(conn, cwd) if t == "file"]
        content = "\n".join(n for _, n in items) or "(nothing)"
        dest_dir = cwd
        dest_name = dest
        if "/" in dest:
            parts = [p for p in dest.split("/") if p]
            *folders, dest_name = parts
            for p in folders:
                dest_dir = ensure_child(conn, dest_dir, p, "folder")
        create_file_record(conn, dest_dir, dest_name, content)
        if move_source:
            for nid, _ in items:
                delete_node_recursive(conn, nid)
        return (f"1 file(s) {'moved' if move_source else 'copied'} to '{dest}'.", True)

    # Wildcard or direct source -> destination
    matches = _resolve_clipboard_matches(conn, cwd, specific, wildcard_on, case_sensitive)
    if not matches:
        return (f"Error: Source '{specific}' not found in current directory.", False)

    dest_resolved = resolve_path(conn, cwd, dest, case_sensitive=case_sensitive)
    if dest_resolved is not None:
        dinfo = get_node_info(conn, dest_resolved)
        if dinfo and dinfo[3] in ("folder", "vcc"):
            count = 0
            for nid, cname, _ctype in matches:
                if dest_resolved == nid:
                    return (f"Error: Cannot {cmd_name} '{cname}' into itself.", False)
                clone_node(conn, nid, dest_resolved, new_name=cname, overwrite=overwrite)
                if move_source:
                    delete_node_recursive(conn, nid)
                count += 1
            return (f"{count} item(s) {'moved' if move_source else 'copied'} to '{dest}'.", True)

    if len(matches) > 1:
        return ("Argument error: Destination must be an existing folder or VCC when using wildcards.", False)

    src_id, _src_name, src_type = matches[0]
    dest_dir = cwd
    dest_name = dest
    if "/" in dest:
        if dest.startswith("/"):
            dest_dir = get_root_id(conn)
        parts = [p for p in dest.split("/") if p]
        if not parts:
            return ("Argument error: Invalid destination path.", False)
        *folders, dest_name = parts
        for p in folders:
            dest_dir = ensure_child(conn, dest_dir, p, "folder")

    if src_type == "file":
        content = read_file_content(conn, src_id)
        existing = find_child(conn, dest_dir, dest_name, case_sensitive=case_sensitive)
        if existing and not overwrite:
            return (f"Error: '{dest_name}' already exists (overwrite is off).", False)
        create_file_record(conn, dest_dir, dest_name, content)
    else:
        clone_node(conn, src_id, dest_dir, new_name=dest_name, overwrite=overwrite)

    if move_source:
        delete_node_recursive(conn, src_id)

    return (f"1 item(s) {'moved' if move_source else 'copied'} to '{dest}'.", True)


def cmd_copy(args, stdin, ctx):
    return _transfer_to_destination(args, ctx, move_source=False)


def cmd_cut_fs(args, stdin, ctx):
    return _transfer_to_destination(args, ctx, move_source=True)


def cmd_del(args, stdin, ctx):
    if len(args) != 1:
        return ("Argument error: 'del' expects 1 filename or wildcard.\nUsage: del <filename|pattern>", False)
    conn = ctx["conn"]
    name = args[0]
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    wildcard_on = ctx.get("settings", {}).get("wildcard", "on") == "on"

    if wildcard_on and has_wildcards(name):
        matches = match_children(conn, ctx["cwd"], name, types=("file",), case_sensitive=case_sensitive)
        if not matches:
            return (f"Error: No files matching '{name}'.", False)
        if not _confirm_wildcard_delete(ctx, f"{len(matches)} file(s) matching '{name}'"):
            return ("Delete cancelled.", False)
        for nid, _fname, _ftype in matches:
            delete_node_recursive(conn, nid)
        return (f"Deleted {len(matches)} file(s): {', '.join(m[1] for m in matches)}.", True)

    child = find_child(conn, ctx["cwd"], name, case_sensitive=case_sensitive)
    if not child:
        return (f"Error: File '{name}' not found.", False)
    if child[1] != "file":
        return (f"Error: '{name}' is a {child[1]}. Use 'rmd {name}' to remove it.", False)

    try:
        delete_node_recursive(conn, child[0])
        return (f"File '{name}' deleted.", True)
    except Exception as e:
        return (f"Error deleting file: {e}", False)


def cmd_rename(args, stdin, ctx):
    if len(args) != 2:
        return (
            f"Argument error: 'rename' expects 2 arguments (<old_name> <new_name>), got {len(args)}.\n"
            "Usage: rename <old_name> <new_name>",
            False,
        )
    old_name, new_name = args[0], args[1]
    if not new_name or new_name in (".", "..") or "/" in new_name or "\\" in new_name:
        return (f"Argument error: Invalid target name '{new_name}'.", False)
    conn = ctx["conn"]
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    child = find_child(conn, ctx["cwd"], old_name, case_sensitive=case_sensitive)
    if not child:
        return (f"Error: '{old_name}' not found in current directory.", False)
    if find_child(conn, ctx["cwd"], new_name, case_sensitive=case_sensitive):
        return (f"Error: '{new_name}' already exists in current directory.", False)
    try:
        with conn:
            conn.execute("UPDATE cmd SET name=? WHERE id=?", (new_name, child[0]))
        return (f"Renamed '{old_name}' to '{new_name}'.", True)
    except Exception as e:
        return (f"Rename failed: {e}", False)


def register():
    return {
        "move": cmd_move,
        "mkd": cmd_mkd,
        "rmd": cmd_rmd,
        "copy": cmd_copy,
        "del": cmd_del,
        "rename": cmd_rename,
    }
