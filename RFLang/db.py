
import os, sqlite3, datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "simcmd.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS cmd (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  parent_id INTEGER,
  name TEXT,
  type TEXT, -- 'folder' or 'file'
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
        # ensure root folder exists
        cur = conn.execute("SELECT id FROM cmd WHERE parent_id IS NULL AND name='/' AND type='folder'")
        if not cur.fetchone():
            conn.execute("INSERT INTO cmd(parent_id, name, type, description) VALUES (NULL, '/', 'folder', 'root')")
    return conn

def get_root_id(conn):
    return conn.execute("SELECT id FROM cmd WHERE parent_id IS NULL AND name='/'").fetchone()[0]

def ensure_child(conn, parent_id, name, type_):
    cur = conn.execute("SELECT id FROM cmd WHERE parent_id=? AND name=?", (parent_id, name))
    row = cur.fetchone()
    if row: return row[0]
    with conn:
        conn.execute("INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, ?, NULL)", (parent_id, name, type_))
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]

def find_child(conn, parent_id, name):
    cur = conn.execute("SELECT id, type FROM cmd WHERE parent_id=? AND name=?", (parent_id, name))
    return cur.fetchone()

def list_children(conn, parent_id):
    return conn.execute("SELECT id, name, type FROM cmd WHERE parent_id=?", (parent_id,)).fetchall()

def create_file_record(conn, dir_id, filename, content=""):
    # Represent a file as a child in cmd + entry in files
    with conn:
        conn.execute("INSERT INTO cmd(parent_id, name, type, description) VALUES (?, ?, 'file', NULL)", (dir_id, filename))
        file_cmd_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute("INSERT INTO files(sim_cmd_id, filename, file_type, description) VALUES (?, ?, 'text', ?)", (file_cmd_id, filename, content))
    return file_cmd_id

def write_file_content(conn, file_cmd_id, content):
    with conn:
        conn.execute("UPDATE files SET description=? WHERE sim_cmd_id=?", (content, file_cmd_id))

def read_file_content(conn, file_cmd_id):
    row = conn.execute("SELECT description FROM files WHERE sim_cmd_id=?", (file_cmd_id,)).fetchone()
    return row[0] if row else ""

def resolve_path(conn, cwd_id, path):
    # supports '/', '..', '.'
    if not path or path == ".":
        return cwd_id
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
            parent = conn.execute("SELECT parent_id FROM cmd WHERE id=?", (cur_id,)).fetchone()[0]
            if parent is not None:
                cur_id = parent
            continue
        child = find_child(conn, cur_id, p)
        if not child:
            return None
        cur_id = child[0]
    return cur_id

def path_string(conn, node_id):
    names = []
    cur = node_id
    while True:
        row = conn.execute("SELECT parent_id, name FROM cmd WHERE id=?", (cur,)).fetchone()
        if not row: break
        parent_id, name = row
        names.append(name)
        if parent_id is None: break
        cur = parent_id
    return "/".join(reversed([n for n in names if n != "/"])) or "/"
