import os, sys, shlex, re
from db import init, connect, get_root_id, path_string, create_file_record, write_file_content
from loader import load_commands_from_dir

def status_bar(message, final=False):
    """
    Displays or updates a status bar at the bottom of the terminal.
    - message: text to show
    - final=True ends the bar and moves to next line
    """
    sys.stdout.write("\r\033[K")  # Clear current line
    sys.stdout.write(f"[STATUS] {message}")
    sys.stdout.flush()
    if final:
        sys.stdout.write("\n")
def preprocess_escapes(line):
    # Replace ^X with placeholder so splitters ignore it
    return re.sub(r"\^(.)", lambda m: f"\x00{ord(m.group(1)):03d}", line)

def postprocess_escapes(s):
    return re.sub(r"\x00(\d{3})", lambda m: chr(int(m.group(1))), s)

def split_operators(line):
    # Return a list of (pipeline, op) where op is one of None, '&&', '||', '&'
    parts = []
    buf = ""
    i = 0
    while i < len(line):
        if line.startswith("&&", i) or line.startswith("||", i):
            parts.append((buf.strip(), line[i:i+2]))
            buf = ""
            i += 2
        elif line[i] == "&":
            parts.append((buf.strip(), "&"))
            buf = ""
            i += 1
        else:
            buf += line[i]
            i += 1
    parts.append((buf.strip(), None))
    return parts

def split_pipeline(segment):
    # split by | not escaped (placeholders already in place)
    return [s.strip() for s in segment.split("|")]

def parse_redirection(cmd):
    # returns (cmd_wo_redir, outfile or None)
    tokens = shlex.split(cmd)
    if ">" in tokens:
        idx = tokens.index(">")
        outfile = tokens[idx+1] if idx+1 < len(tokens) else None
        base = " ".join(tokens[:idx])
        return base, outfile
    return cmd, None

def execute_command(raw, ctx, stdin=""):
    raw = raw.strip()
    if not raw:
        return ("", True)
    cmd_str, outfile = parse_redirection(raw)
    tokens = shlex.split(cmd_str)
    if not tokens:
        return ("", True)
    name = tokens[0]
    args = tokens[1:]
    dispatch = ctx["dispatch"]
    if name not in dispatch:
        return (f"'{name}' is not recognized as an internal or external command.", False)
    out, ok = dispatch[name](args, stdin, ctx)
    if outfile:
        # write to virtual file in current directory
        conn = ctx["conn"]
        file_id = create_file_record(conn, ctx["cwd"], outfile.strip('\"'), out or "")
        out = ""  # suppress console output on redirect
    return (out, ok)

def run_pipeline(pipes, ctx):
    stdin = ""
    last_ok = True
    output = ""
    for i, part in enumerate(pipes):
        out, ok = execute_command(part, ctx, stdin=stdin)
        last_ok = ok
        stdin = out
        output = out
    return output, last_ok

def prompt(ctx):
    path = path_string(ctx["conn"], ctx["cwd"])
    return f"{path}> "

def main():
    conn = init()
    cwd = get_root_id(conn)
    # load built-in commands
    dispatch = {}
    dispatch.update(load_commands_from_dir(os.path.join(os.path.dirname(__file__), "commands")))
    # load packages
    pkg_dir = os.path.join(os.path.dirname(__file__), "pkg")
    os.makedirs(pkg_dir, exist_ok=True)
    dispatch.update(load_commands_from_dir(pkg_dir))
    ctx = {
        "conn": conn,
        "cwd": cwd,
        "dispatch": dispatch,
        "pkg_dir": pkg_dir
    }
    print("Radiant Interpruter RFLang 1.2 CMD. Type 'help' to list commands. Ctrl+C to quit.")
    while True:
        try:
            line = input(prompt(ctx))
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        line = line.strip()
        if not line:
            continue
        # apply escapes
        safe = preprocess_escapes(line)
        # split by sequence operators
        segments = split_operators(safe)
        last_ok = True
        for seg, op in segments:
            if not seg:
                continue
            # pipelines within segment
            pipes = [postprocess_escapes(p) for p in split_pipeline(seg)]
            out, ok = run_pipeline(pipes, ctx)
            if out:
                print(out)
            last_ok = ok
            if op == "&&" and not last_ok:
                break
            if op == "||" and last_ok:
                break
            # '&' just continues
        # loop back for next input

if __name__ == "__main__":
    main()
