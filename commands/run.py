import os
import shlex

from db import find_child, read_file_content, resolve_path


def _read_rfe_source(file_arg, ctx):
    """Resolve a .rfe file from the real PC or the virtual filesystem."""
    ext = os.path.splitext(file_arg)[1].lower()
    if ext != ".rfe":
        if ext == ".kgdr":
            return None, None, "Error: '.kgdr' files are no longer supported. Only '.rfe' files are supported."
        return None, None, f"Error: Unsupported file extension '{ext or '(none)'}'. Only '.rfe' files are supported."

    # 1. Check host filesystem (CWD or RFLang base_dir)
    candidates = [file_arg]
    if not os.path.isabs(file_arg):
        candidates.append(os.path.abspath(file_arg))
        if ctx.get("base_dir"):
            candidates.append(os.path.join(ctx["base_dir"], file_arg))

    for candidate in candidates:
        if os.path.isfile(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                return candidate, f.read().splitlines(), None

    # 2. Check virtual filesystem
    conn = ctx["conn"]
    node_id = resolve_path(conn, ctx["cwd"], file_arg)
    if node_id is None:
        child = find_child(conn, ctx["cwd"], file_arg)
        if child and child[1] == "file":
            node_id = child[0]
    if node_id is not None:
        row = conn.execute("SELECT type FROM cmd WHERE id=?", (node_id,)).fetchone()
        if row and row[0] == "file":
            content = read_file_content(conn, node_id)
            return f"vfs:{file_arg}", content.splitlines(), None

    return None, None, f"Error: File '{file_arg}' not found on PC or in virtual directory."


def run(args, stdin, ctx):
    if len(args) != 1:
        return (
            f"Argument error: 'run' expects exactly 1 file argument (<file.rfe>), got {len(args)}.\n"
            "Usage: run <file.rfe>",
            False,
        )

    file_arg = args[0]
    try:
        source_label, lines, err = _read_rfe_source(file_arg, ctx)
    except PermissionError:
        return (f"Permission error: Cannot read '{file_arg}'.", False)
    except UnicodeDecodeError:
        return (f"Encoding error: File '{file_arg}' is not valid UTF-8 text.", False)
    except Exception as e:
        return (f"Error reading '{file_arg}': {e}", False)

    if err:
        return (err, False)

    if not lines or not any(l.strip() and not l.strip().startswith("#") for l in lines):
        return (f"Error: File '{source_label}' has no executable commands.", False)

    output_lines = [f"=== Running {source_label} ==="]

    for line_num, raw_line in enumerate(lines, 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        output_lines.append(f"[Line {line_num}] {line}")

        if "exec_line" in ctx and callable(ctx["exec_line"]):
            result, success = ctx["exec_line"](line, print_output=False)
        else:
            try:
                tokens = shlex.split(line)
            except ValueError as e:
                result, success = f"Syntax error: {e}", False
            else:
                if not tokens:
                    continue
                cmd_name, cmd_args = tokens[0], tokens[1:]
                if cmd_name not in ctx["dispatch"]:
                    result = (
                        f"Unknown command '{cmd_name}'. "
                        "Type 'help' to see available commands, or 'help <command>' for usage."
                    )
                    success = False
                else:
                    result, success = ctx["dispatch"][cmd_name](cmd_args, "", ctx)

        if result:
            for rline in result.splitlines():
                output_lines.append(f"  {rline}")

        if not success:
            output_lines.append(f"Execution stopped at line {line_num}: {line}")
            return ("\n".join(output_lines), False)

    output_lines.append(f"=== Completed {source_label} ===")
    return ("\n".join(output_lines), True)


def register():
    return {"run": run}
