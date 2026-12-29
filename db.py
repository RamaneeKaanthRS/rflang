import base64
import copy
import fnmatch
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "simcmd.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS cmd (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  parent_id INTEGER,
  name TEXT,
  type TEXT, -- 'folder', 'vcc', or 'file'
  description TEXT,
  FOREIGN KEY(parent_id) REFERENCES cmd(id)
);
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sim_cmd_id INTEGER,
  filename TEXT,
  file_type TEXT,
  description TEXT,
  FOREIGN KEY(sim_cmd_id) REFERENCES cmd(id)
);
CREATE TABLE IF NOT EXISTS packages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT,
  path TEXT,
  description TEXT
);
CREATE TABLE IF NOT EXISTS registry (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  package_id INTEGER,
  install_date TEXT,
  version TEXT,
  description TEXT,
  FOREIGN KEY(package_id) REFERENCES packages(id)
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


def connect():
    os.makedirs(os.path.join(os.path.dirname(__file__), "data"), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init():
    conn = connect()
    with conn:
        for stmt in SCHEMA.strip().split(";"):
            if stmt.strip():
                conn.execute(stmt + ";")
        cur = conn.execute("SELECT id FROM cmd WHERE parent_id IS NULL AND name='/' AND type='folder'")
        if not cur.fetchone():
            conn.execute("INSERT INTO cmd(parent_id, name, type, description) VALUES (NULL, '/', 'folder', 'root')")
    return conn


def get_root_id(conn):
    return conn.execute("SELECT id FROM cmd WHERE parent_id IS NULL AND name='/'").fetchone()[0]


def get_node_info(conn, node_id):
    return conn.execute("SELECT id, parent_id, name, type, description FROM cmd WHERE id=?", (node_id,)).fetchone()


def ensure_child(conn, parent_id, name, type_):
    cur = conn.execute("SELECT id, type FROM cmd WHERE parent_id=? AND name=?", (parent_id, name))
    row = cur.fetchone()
    if row:
        return row[0]
    with conn:
        conn.execute(
            "INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, ?, NULL)",
            (parent_id, name, type_),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def create_vcc(conn, parent_id, name):
    """Create a Virtual Computer Copy (type='vcc') inside parent_id. Raises ValueError if name exists."""
    existing = find_child(conn, parent_id, name)
    if existing:
        raise ValueError(f"An item named '{name}' ({existing[1]}) already exists in this directory.")
    with conn:
        conn.execute(
            "INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, 'vcc', 'Virtual Computer Copy')",
            (parent_id, name),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def find_child(conn, parent_id, name, case_sensitive=True):
    if case_sensitive:
        cur = conn.execute("SELECT id, type FROM cmd WHERE parent_id=? AND name=?", (parent_id, name))
        return cur.fetchone()
    rows = conn.execute("SELECT id, name, type FROM cmd WHERE parent_id=?", (parent_id,)).fetchall()
    target = name.lower()
    for nid, nname, ntype in rows:
        if nname.lower() == target:
            return (nid, ntype)
    return None


def list_children(conn, parent_id):
    return conn.execute(
        "SELECT id, name, type FROM cmd WHERE parent_id=? ORDER BY CASE type WHEN 'vcc' THEN 0 WHEN 'folder' THEN 1 ELSE 2 END, name",
        (parent_id,),
    ).fetchall()


def has_wildcards(text):
    return any(ch in text for ch in ("*", "?", "["))


def match_children(conn, parent_id, pattern, types=None, case_sensitive=True):
    """Match children of parent_id using wildcard pattern ('*', '?', etc.)."""
    children = list_children(conn, parent_id)
    results = []
    pat = pattern if case_sensitive else pattern.lower()
    for nid, name, ntype in children:
        if types is not None and ntype not in types:
            continue
        candidate = name if case_sensitive else name.lower()
        if fnmatch.fnmatchcase(candidate, pat):
            results.append((nid, name, ntype))
    return results


def create_file_record(conn, dir_id, filename, content="", file_type="text"):
    """Create or overwrite a virtual file record in dir_id."""
    existing = find_child(conn, dir_id, filename)
    if existing:
        file_cmd_id, existing_type = existing
        if existing_type != "file":
            raise ValueError(f"Cannot overwrite {existing_type} '{filename}' with a file.")
        with conn:
            row = conn.execute("SELECT id FROM files WHERE sim_cmd_id=?", (file_cmd_id,)).fetchone()
            if row:
                conn.execute(
                    "UPDATE files SET file_type=?, description=? WHERE sim_cmd_id=?",
                    (file_type, content, file_cmd_id),
                )
            else:
                conn.execute(
                    "INSERT INTO files(sim_cmd_id, filename, file_type, description) VALUES (?, ?, ?, ?)",
                    (file_cmd_id, filename, file_type, content),
                )
        return file_cmd_id

    with conn:
        conn.execute("INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, 'file', NULL)", (dir_id, filename))
        file_cmd_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            "INSERT INTO files(sim_cmd_id, filename, file_type, description) VALUES (?, ?, ?, ?)",
            (file_cmd_id, filename, file_type, content),
        )
    return file_cmd_id


def write_file_content(conn, file_cmd_id, content):
    with conn:
        conn.execute("UPDATE files SET description=? WHERE sim_cmd_id=?", (content, file_cmd_id))


def read_file_content(conn, file_cmd_id):
    row = conn.execute("SELECT description FROM files WHERE sim_cmd_id=?", (file_cmd_id,)).fetchone()
    return row[0] if row else ""


def delete_node_recursive(conn, node_id):
    """Recursively delete node_id and all its descendants."""
    def _del(nid):
        for (cid, _, _) in list_children(conn, nid):
            _del(cid)
        conn.execute("DELETE FROM files WHERE sim_cmd_id=?", (nid,))
        conn.execute("DELETE FROM cmd WHERE id=?", (nid,))

    with conn:
        _del(node_id)


def clone_node(conn, src_id, dest_parent_id, new_name=None, overwrite=True):
    """Recursively copy a file, folder, or VCC into dest_parent_id."""
    info = get_node_info(conn, src_id)
    if not info:
        raise ValueError("Source node no longer exists.")
    _sid, _sparent, src_name, src_type, src_desc = info
    target_name = new_name or src_name

    if src_type == "file":
        existing = find_child(conn, dest_parent_id, target_name)
        if existing and not overwrite:
            raise ValueError(f"File '{target_name}' already exists (overwrite is off).")
        row = conn.execute("SELECT file_type, description FROM files WHERE sim_cmd_id=?", (src_id,)).fetchone()
        ftype, content = (row[0], row[1]) if row else ("text", "")
        return create_file_record(conn, dest_parent_id, target_name, content or "", file_type=ftype or "text")

    existing = find_child(conn, dest_parent_id, target_name)
    if existing:
        if existing[1] == "file":
            raise ValueError(f"Cannot overwrite file '{target_name}' with a {src_type}.")
        dest_node_id = existing[0]
    else:
        with conn:
            conn.execute(
                "INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, ?, ?)",
                (dest_parent_id, target_name, src_type, src_desc),
            )
            dest_node_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

    for cid, cname, _ctype in list_children(conn, src_id):
        clone_node(conn, cid, dest_node_id, new_name=cname, overwrite=overwrite)
    return dest_node_id


def resolve_path(conn, cwd_id, path, case_sensitive=True):
    if not path or path == ".":
        return cwd_id
    path = path.replace("\\", "/")
    if path.startswith("/"):
        cur_id = get_root_id(conn)
        parts = [p for p in path.split("/") if p]
    else:
        cur_id = cwd_id
        parts = [p for p in path.split("/") if p]
    for p in parts:
        if p == ".":
            continue
        if p == "..":
            row = conn.execute("SELECT parent_id FROM cmd WHERE id=?", (cur_id,)).fetchone()
            if row and row[0] is not None:
                cur_id = row[0]
            continue
        child = find_child(conn, cur_id, p, case_sensitive=case_sensitive)
        if not child:
            return None
        cur_id = child[0]
    return cur_id


def path_string(conn, node_id):
    names = []
    cur = node_id
    while True:
        row = conn.execute("SELECT parent_id, name FROM cmd WHERE id=?", (cur,)).fetchone()
        if not row:
            break
        parent_id, name = row
        if parent_id is None:
            break
        names.append(name)
        cur = parent_id
    if not names:
        return "/"
    return "/" + "/".join(reversed(names))


def list_all_folders(conn):
    """Return list of (id, name, full_path) for all folders in RFLang."""
    rows = conn.execute("SELECT id, name FROM cmd WHERE type='folder' ORDER BY id").fetchall()
    result = [(nid, name, path_string(conn, nid)) for nid, name in rows]
    result.sort(key=lambda item: (item[2] != "/", item[2].lower()))
    return result


def list_all_vccs(conn):
    """Return list of (id, name, full_path) for all VCCs in RFLang."""
    rows = conn.execute("SELECT id, name FROM cmd WHERE type='vcc' ORDER BY id").fetchall()
    result = [(nid, name, path_string(conn, nid)) for nid, name in rows]
    result.sort(key=lambda item: item[2].lower())
    return result


def get_enclosing_vcc(conn, node_id):
    """Return (id, name, full_path) of the nearest enclosing VCC (or self if node is a VCC), else None."""
    cur = node_id
    while cur is not None:
        row = conn.execute("SELECT id, parent_id, name, type FROM cmd WHERE id=?", (cur,)).fetchone()
        if not row:
            break
        nid, parent_id, name, ntype = row
        if ntype == "vcc":
            return (nid, name, path_string(conn, nid))
        cur = parent_id
    return None


def _read_host_file(filepath):
    with open(filepath, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
        ext = os.path.splitext(filepath)[1].lower().lstrip(".") or "text"
        return text, ext
    except UnicodeDecodeError:
        encoded = base64.b64encode(raw).decode("ascii")
        return f"[binary:{len(raw)} bytes]\n{encoded}", "binary"


def import_host_path(conn, host_path, dest_node_id):
    """
    Import a file or directory from the real PC into dest_node_id (folder or vcc).
    Returns (files_count, folders_count).
    """
    host_path = os.path.abspath(os.path.expanduser(host_path))
    if os.path.isfile(host_path):
        content, ftype = _read_host_file(host_path)
        create_file_record(conn, dest_node_id, os.path.basename(host_path), content, file_type=ftype)
        return (1, 0)

    if os.path.isdir(host_path):
        folder_name = os.path.basename(host_path.rstrip("/\\")) or "imported"
        existing = find_child(conn, dest_node_id, folder_name)
        if existing and existing[1] == "file":
            raise ValueError(f"Cannot import folder '{folder_name}': a file with that name already exists at destination.")
        target_dir_id = ensure_child(conn, dest_node_id, folder_name, "folder")
        files_count = 0
        folders_count = 1
        for entry in sorted(os.listdir(host_path)):
            sub_path = os.path.join(host_path, entry)
            f_cnt, d_cnt = import_host_path(conn, sub_path, target_dir_id)
            files_count += f_cnt
            folders_count += d_cnt
        return (files_count, folders_count)

    raise FileNotFoundError(f"Host path does not exist: {host_path}")


# --- Settings persistence ---
def load_all_settings(conn, defaults):
    merged = dict(defaults)
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    for k, v in rows:
        merged[k] = v
    return merged


def save_setting(conn, key, value):
    with conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def delete_setting(conn, key):
    with conn:
        conn.execute("DELETE FROM settings WHERE key=?", (key,))


# --- Version History Snapshots (for undo / redo) ---
def capture_snapshot(conn, cwd_id, vars_dict, functions_dict):
    cmd_rows = conn.execute("SELECT id, parent_id, name, type, description FROM cmd ORDER BY id").fetchall()
    file_rows = conn.execute("SELECT id, sim_cmd_id, filename, file_type, description FROM files ORDER BY id").fetchall()
    return {
        "cmd": cmd_rows,
        "files": file_rows,
        "cwd": cwd_id,
        "vars": copy.deepcopy(vars_dict),
        "functions": copy.deepcopy(functions_dict),
    }


def restore_snapshot(conn, snap):
    conn.execute("PRAGMA foreign_keys = OFF;")
    try:
        with conn:
            conn.execute("DELETE FROM files")
            conn.execute("DELETE FROM cmd")
            conn.executemany(
                "INSERT INTO cmd(id, parent_id, name, type, description) VALUES (?, ?, ?, ?, ?)",
                snap["cmd"],
            )
            conn.executemany(
                "INSERT INTO files(id, sim_cmd_id, filename, file_type, description) VALUES (?, ?, ?, ?, ?)",
                snap["files"],
            )
    finally:
        conn.execute("PRAGMA foreign_keys = ON;")

    cwd_id = snap["cwd"]
    if not get_node_info(conn, cwd_id):
        cwd_id = get_root_id(conn)
    return cwd_id, copy.deepcopy(snap["vars"]), copy.deepcopy(snap["functions"])
