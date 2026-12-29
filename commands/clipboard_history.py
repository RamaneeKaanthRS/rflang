# commands/clipboard_history.py
# Clipboard (paste) and Version History (undo, redo, history) commands for RFLang.

from db import (
    clone_node,
    delete_node_recursive,
    find_child,
    get_node_info,
    path_string,
    resolve_path,
    restore_snapshot,
)


def cmd_paste(args, stdin, ctx):
    if len(args) > 1:
        return (
            f"Argument error: 'paste' accepts at most 1 destination/name argument, got {len(args)}.\n"
            "Usage: paste [destination_folder_or_new_name]",
            False,
        )

    clip = ctx.get("clipboard")
    if not clip or not clip.get("items"):
        return ("Clipboard is empty. Use 'copy <item>' or 'cut <item>' first.", False)

    conn = ctx["conn"]
    cwd = ctx["cwd"]
    overwrite = ctx.get("settings", {}).get("overwrite", "on") == "on"
    case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
    mode = clip["mode"]  # 'copy' or 'cut'
    items = clip["items"]

    dest_dir = cwd
    rename_single = None

    if args:
        arg = args[0]
        resolved = resolve_path(conn, cwd, arg, case_sensitive=case_sensitive)
        if resolved is not None:
            info = get_node_info(conn, resolved)
            if info and info[3] in ("folder", "vcc"):
                dest_dir = resolved
            elif len(items) == 1:
                rename_single = arg
            else:
                return (f"Error: '{arg}' is a file, not a destination folder.", False)
        else:
            if len(items) == 1 and "/" not in arg and "\\" not in arg:
                rename_single = arg
            else:
                return (f"Error: Destination '{arg}' not found.", False)

    pasted_names = []
    for item in items:
        src_id = item["id"]
        src_info = get_node_info(conn, src_id)
        if not src_info:
            return (f"Error: Source item '{item['name']}' no longer exists.", False)
        target_name = rename_single or item["name"]

        # Prevent pasting a folder/VCC into itself
        if dest_dir == src_id:
            return (f"Error: Cannot paste '{item['name']}' into itself.", False)

        try:
            clone_node(conn, src_id, dest_dir, new_name=target_name, overwrite=overwrite)
        except ValueError as e:
            return (f"Paste error: {e}", False)
        pasted_names.append(target_name)

    if mode == "cut":
        for item in items:
            # Skip deleting if pasted in place with identical name & folder
            if dest_dir == item["parent_id"] and (rename_single is None or rename_single == item["name"]):
                continue
            if get_node_info(conn, item["id"]):
                delete_node_recursive(conn, item["id"])
        ctx["clipboard"] = None

    dest_path = path_string(conn, dest_dir)
    verb = "Moved" if mode == "cut" else "Pasted"
    return (f"{verb} {len(pasted_names)} item(s) to '{dest_path}': {', '.join(pasted_names)}", True)


def cmd_undo(args, stdin, ctx):
    if len(args) > 1:
        return ("Argument error: 'undo' accepts at most 1 step count.\nUsage: undo [steps]", False)
    steps = 1
    if args:
        try:
            steps = int(args[0])
            if steps <= 0:
                raise ValueError
        except ValueError:
            return (f"Argument error: Invalid step count '{args[0]}'. Must be a positive integer.", False)

    undo_stack = ctx.get("undo_stack", [])
    if not undo_stack:
        return ("Nothing to undo (version history is empty).", False)

    limit = int(ctx.get("settings", {}).get("version_history", "5"))
    redo_stack = ctx.setdefault("redo_stack", [])
    conn = ctx["conn"]

    actual = min(steps, len(undo_stack))
    undone_labels = []
    for _ in range(actual):
        from db import capture_snapshot
        cur_snap = capture_snapshot(conn, ctx["cwd"], ctx["vars"], ctx["functions"])
        entry = undo_stack.pop()
        redo_stack.append({"label": entry["label"], "snap": cur_snap})
        if limit > 0 and len(redo_stack) > limit:
            del redo_stack[:-limit]
        elif limit == 0:
            redo_stack.clear()

        new_cwd, new_vars, new_funcs = restore_snapshot(conn, entry["snap"])
        ctx["cwd"] = new_cwd
        ctx["vars"] = new_vars
        ctx["functions"] = new_funcs
        undone_labels.append(entry["label"])

    return (f"Undid {actual} step(s): {', '.join(undone_labels)}", True)


def cmd_redo(args, stdin, ctx):
    if len(args) > 1:
        return ("Argument error: 'redo' accepts at most 1 step count.\nUsage: redo [steps]", False)
    steps = 1
    if args:
        try:
            steps = int(args[0])
            if steps <= 0:
                raise ValueError
        except ValueError:
            return (f"Argument error: Invalid step count '{args[0]}'. Must be a positive integer.", False)

    redo_stack = ctx.get("redo_stack", [])
    if not redo_stack:
        return ("Nothing to redo.", False)

    limit = int(ctx.get("settings", {}).get("version_history", "5"))
    undo_stack = ctx.setdefault("undo_stack", [])
    conn = ctx["conn"]

    actual = min(steps, len(redo_stack))
    redone_labels = []
    for _ in range(actual):
        from db import capture_snapshot
        cur_snap = capture_snapshot(conn, ctx["cwd"], ctx["vars"], ctx["functions"])
        entry = redo_stack.pop()
        undo_stack.append({"label": entry["label"], "snap": cur_snap})
        if limit > 0 and len(undo_stack) > limit:
            del undo_stack[:-limit]

        new_cwd, new_vars, new_funcs = restore_snapshot(conn, entry["snap"])
        ctx["cwd"] = new_cwd
        ctx["vars"] = new_vars
        ctx["functions"] = new_funcs
        redone_labels.append(entry["label"])

    return (f"Redid {actual} step(s): {', '.join(redone_labels)}", True)


def cmd_history(args, stdin, ctx):
    if args:
        return ("Argument error: 'history' does not accept arguments.", False)
    limit = int(ctx.get("settings", {}).get("version_history", "5"))
    undo_stack = ctx.get("undo_stack", [])
    redo_stack = ctx.get("redo_stack", [])
    lines = [f"Version History (limit: {limit} steps — change with 'set version_history <n>'):"]
    if not undo_stack and not redo_stack:
        lines.append("  (no recorded changes yet)")
        return ("\n".join(lines), True)

    if undo_stack:
        lines.append("  Undo stack (oldest -> newest):")
        for idx, entry in enumerate(undo_stack, 1):
            lines.append(f"    {idx}. {entry['label']}")
    if redo_stack:
        lines.append("  Redo stack (next to redo first):")
        for idx, entry in enumerate(reversed(redo_stack), 1):
            lines.append(f"    {idx}. {entry['label']}")
    return ("\n".join(lines), True)


def register():
    return {
        "paste": cmd_paste,
        "undo": cmd_undo,
        "redo": cmd_redo,
        "history": cmd_history,
    }
