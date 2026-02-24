import os
from db import (
    ensure_child, find_child, list_children, resolve_path,
    path_string, create_file_record, write_file_content
)
status_bar = lambda msg, final=False: print(f"\r{msg}{' '*10}", end="\n" if final else "")  
# ---------------------------------------------
# File Copy Helper with Status Bar
# ---------------------------------------------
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
                percent = int((copied / size) * 100)
                status_bar(f"Copying {src} → {dst} ... {percent}%")
        status_bar(f"Copy completed: {src} → {dst}", final=True)
        return True
    except Exception as e:
        status_bar(f"Error: {e}", final=True)
        return False

# ---------------------------------------------
# Commands
# ---------------------------------------------
def cmd_move(args, stdin, ctx):
    if not args:
        return ("Usage: move <path>", False)
    conn = ctx["conn"]
    target = resolve_path(conn, ctx["cwd"], args[0])
    if target is None:
        return ("Path not found", False)
    ctx["cwd"] = target
    return ("", True)

def cmd_mkd(args, stdin, ctx):
    if not args:
        return ("Usage: mkd <foldername>", False)
    conn = ctx["conn"]
    ensure_child(conn, ctx["cwd"], args[0], "folder")
    return ("", True)

def cmd_rmd(args, stdin, ctx):
    if not args:
        return ("Usage: rmd <foldername>", False)
    conn = ctx["conn"]
    child = find_child(conn, ctx["cwd"], args[0])
    if not child or child[1] != "folder":
        return ("Folder not found", False)
    child_id = child[0]

    def delete_node(node_id):
        for (cid, _, _) in list_children(conn, node_id):
            delete_node(cid)
        conn.execute("DELETE FROM files WHERE sim_cmd_id=?", (node_id,))
        conn.execute("DELETE FROM cmd WHERE id=?", (node_id,))

    try:
        conn.execute("BEGIN")
        delete_node(child_id)
        conn.commit()
        return ("Folder removed", True)
    except Exception as e:
        conn.rollback()
        return (f"Error removing folder: {e}", False)

def cmd_copy(args, stdin, ctx):
    conn = ctx["conn"]
    tokens = args[:]
    if not tokens:
        return ("Usage: copy [-all | -s <file>] > <Destination>", False)

    specific = None
    copy_all = False
    dest = None
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "-all":
            copy_all = True
            i += 1
        elif t == "-s" and i + 1 < len(tokens):
            specific = tokens[i + 1]
            i += 2
        elif t == ">" and i + 1 < len(tokens):
            dest = tokens[i + 1].strip('"')
            i += 2
        else:
            if specific is None and not copy_all and dest is None:
                specific = t.strip('"')
            i += 1

    if dest is None:
        return ("Destination required using >", False)

    dest_dir = ctx["cwd"]
    dest_name = dest
    if "/" in dest:
        parts = [p for p in dest.split("/") if p]
        *folders, dest_name = parts
        for p in folders:
            dest_dir = ensure_child(conn, dest_dir, p, "folder")

    content = ""
    if copy_all:
        items = [n for (_id, n, t) in list_children(conn, ctx["cwd"]) if t == "file"]
        content = "\n".join(items) or "(nothing)"
    elif specific:
        child = find_child(conn, ctx["cwd"], specific)
        if not child:
            return (f"File not found: {specific}", False)
        content = specific
    else:
        return ("Nothing to copy", False)

    file_id = create_file_record(conn, dest_dir, dest_name, content)
    return (f"1 file(s) copied to {dest}", True)

def cmd_del(args, stdin, ctx):
    if not args:
        return ("Usage: del <filename>", False)
    conn = ctx["conn"]
    name = args[0]
    child = find_child(conn, ctx["cwd"], name)
    if not child or child[1] != "file":
        return ("File not found", False)

    node_id = child[0]
    try:
        with conn:
            conn.execute("DELETE FROM files WHERE sim_cmd_id=?", (node_id,))
            conn.execute("DELETE FROM cmd WHERE id=?", (node_id,))
        return ("File deleted", True)
    except Exception as e:
        return (f"Error deleting file: {e}", False)

def cmd_rename(args, stdin, ctx):
    if len(args) != 2:
        return ("Usage: rename <old> <new>", False)
    conn = ctx["conn"]
    child = find_child(conn, ctx["cwd"], args[0])
    if not child:
        return ("Not found", False)
    try:
        with conn:
            conn.execute("UPDATE cmd SET name=? WHERE id=?", (args[1], child[0]))
        return ("Renamed successfully", True)
    except Exception as e:
        return (f"Rename failed: {e}", False)

# ---------------------------------------------
# Register
# ---------------------------------------------
def register():
    return {
        "move": cmd_move,
        "mkd": cmd_mkd,
        "rmd": cmd_rmd,
        "copy": cmd_copy,
        "del": cmd_del,
        "rename": cmd_rename,
    }