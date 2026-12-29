import datetime
import os
import re
import sys

from commands.rfmath import eval_expr
from commands.set_cmd import DEFAULT_SETTINGS
from db import (
    capture_snapshot,
    create_file_record,
    find_child,
    get_enclosing_vcc,
    get_root_id,
    init,
    list_children,
    load_all_settings,
    path_string,
    read_file_content,
    resolve_path,
)
from loader import load_commands_from_dir

try:
    import readline
except ImportError:
    readline = None

READONLY_CMDS = {
    "list", "help", "echo", "clear", "exit", "history", "undo", "redo",
    "systeminfo", "ipcfg", "request", "tracert", "dnsqerry", "calc", "test",
    "access", "allow", "scandsk", "custom",
}

NO_BARE_EXPAND_CMDS = {"define", "set", "unset", "help", "custom", "uninstall"}


def _enable_ansi_on_windows():
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        kernel32.SetConsoleMode(handle, ctypes.c_uint32(mode.value | 0x0004))
    except Exception:
        pass


def status_bar(message, final=False):
    sys.stdout.write("\r\033[K")
    sys.stdout.write(f"[STATUS] {message}")
    sys.stdout.flush()
    if final:
        sys.stdout.write("\n")


def preprocess_escapes(line):
    return re.sub(r"\^(.)", lambda m: f"\x00{ord(m.group(1)):03d}", line)


def postprocess_escapes(s):
    return re.sub(r"\x00(\d{3})", lambda m: chr(int(m.group(1))), s)


def split_operators(line):
    """Quote-aware split into [(segment, op), ...] for &&, ||, &, ;."""
    parts = []
    buf = []
    i = 0
    in_quote = None
    brace_depth = 0
    while i < len(line):
        ch = line[i]
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
            buf.append(ch)
            i += 1
            continue

        if in_quote is None:
            if ch == "{":
                brace_depth += 1
            elif ch == "}" and brace_depth > 0:
                brace_depth -= 1

            if brace_depth == 0:
                if line.startswith("&&", i) or line.startswith("||", i):
                    parts.append(("".join(buf).strip(), line[i : i + 2]))
                    buf = []
                    i += 2
                    continue
                if ch in ("&", ";"):
                    parts.append(("".join(buf).strip(), ch))
                    buf = []
                    i += 1
                    continue

        buf.append(ch)
        i += 1

    parts.append(("".join(buf).strip(), None))
    return parts


def split_pipeline(segment):
    """Quote-aware split by '|'."""
    pipes = []
    buf = []
    in_quote = None
    brace_depth = 0
    for ch in segment:
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
            buf.append(ch)
        elif ch == "{" and in_quote is None:
            brace_depth += 1
            buf.append(ch)
        elif ch == "}" and in_quote is None and brace_depth > 0:
            brace_depth -= 1
            buf.append(ch)
        elif ch == "|" and in_quote is None and brace_depth == 0:
            pipes.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    pipes.append("".join(buf).strip())
    return pipes


def tokenize_with_quotes(text):
    """
    Tokenize command text while preserving quote kind: None, '"', or "'".
    Returns [(token_value, quote_kind), ...].
    """
    tokens = []
    buf = []
    in_quote = None
    token_quote = None
    in_token = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_quote:
            if ch == "\\" and in_quote == '"' and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            else:
                buf.append(ch)
            i += 1
            continue

        if ch.isspace():
            if in_token:
                tokens.append(("".join(buf), token_quote))
                buf = []
                in_token = False
                token_quote = None
            i += 1
            continue

        if ch in ('"', "'"):
            in_quote = ch
            if not in_token:
                in_token = True
                token_quote = ch
            i += 1
            continue

        if not in_token:
            in_token = True
        buf.append(ch)
        i += 1

    if in_quote is not None:
        raise ValueError("No closing quotation")
    if in_token:
        tokens.append(("".join(buf), token_quote))
    return tokens


def _expand_sigil_vars(text, ctx):
    variables = ctx.get("vars", {})
    pattern = re.compile(r"%([A-Za-z0-9_]+|\?)%|\$\{([A-Za-z0-9_]+|\?)\}|\$([A-Za-z0-9_]+|\?)")

    def _repl(match):
        name = match.group(1) or match.group(2) or match.group(3)
        if name in ("errorlevel", "ERRORLEVEL", "?"):
            return str(ctx.get("last_status", 0))
        if name in variables:
            return str(variables[name])
        return match.group(0)

    return pattern.sub(_repl, text)


def expand_tokens(qtokens, ctx):
    """
    Expand %var%, $var, and unquoted bare variable names in command arguments.
    Returns list of string tokens.
    """
    if not qtokens:
        return []
    vars_dict = ctx.get("vars", {})
    funcs_dict = ctx.get("functions", {})
    cmd_name = qtokens[0][0]
    if qtokens[0][1] is None:
        cmd_name = _expand_sigil_vars(cmd_name, ctx)

    result = [cmd_name]
    skip_bare = cmd_name in NO_BARE_EXPAND_CMDS or cmd_name in ("if", "test", "calc")

    for idx, (tok, qkind) in enumerate(qtokens[1:], start=1):
        if qkind == "'":
            result.append(tok)
            continue
        expanded = _expand_sigil_vars(tok, ctx)
        # Bare variable expansion only for unquoted tokens
        if qkind is None and not skip_bare:
            # Don't clobber existing child name in cwd for fs commands or new names in mkd/rename
            should_skip = False
            if cmd_name == "mkd":
                should_skip = True
            elif cmd_name == "rename" and idx == 2:
                should_skip = True
            elif cmd_name in ("move", "rmd", "del", "copy", "cut", "rename") and find_child(
                ctx["conn"], ctx["cwd"], expanded, case_sensitive=ctx.get("settings", {}).get("case_sensitive", "on") == "on"
            ):
                should_skip = True

            if not should_skip:
                if expanded in vars_dict:
                    expanded = str(vars_dict[expanded])
                elif expanded in funcs_dict:
                    fn = funcs_dict[expanded]
                    expanded = f"<func({', '.join(fn['params'])}) {{ {fn['body']} }}>"
        result.append(expanded)
    return result


def parse_redirection(tokens):
    for op, append_mode in ((">>", True), (">", False)):
        if op in tokens:
            idx = tokens.index(op)
            if idx + 1 >= len(tokens):
                return None, None, False, f"Syntax error: expected filename after '{op}'."
            if idx + 2 < len(tokens):
                return None, None, False, f"Syntax error: unexpected token '{tokens[idx + 2]}' after redirection target."
            outfile = tokens[idx + 1]
            return tokens[:idx], outfile, append_mode, None
    return tokens, None, False, None


def _try_parse_assignment(raw):
    """
    Detect variable/function assignment syntax:
      name = value
      name=value
      name(p1, p2) = body
    Returns (kind, name, params, rhs) or None.
    """
    # Function definition shorthand: name(p1, p2) = body
    m_fn = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*=\s*(.+)$", raw)
    if m_fn:
        name = m_fn.group(1)
        params = [p.strip() for p in m_fn.group(2).split(",") if p.strip()]
        body = m_fn.group(3).strip()
        if body.startswith("{") and body.endswith("}"):
            body = body[1:-1].strip()
        return ("func", name, params, body)

    m_var = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", raw)
    if m_var:
        name = m_var.group(1)
        rhs = m_var.group(2).strip()
        return ("var", name, [], rhs)

    return None


def _assign_value(kind, name, params, rhs, ctx):
    if name in ctx.get("builtins", set()):
        return (f"Error: '{name}' is a built-in command name and cannot be used as a variable.", False)

    if kind == "func":
        ctx["functions"][name] = {"params": params, "body": rhs}
        ctx["vars"].pop(name, None)
        return (f"Function '{name}({', '.join(params)})' stored.", True)

    # Check function expressions on RHS:
    # 1. func(a, b): body   or   func: body
    m_func_kw = re.match(r"^func(?:\s*\(([^)]*)\))?\s*:\s*(.+)$", rhs)
    if m_func_kw:
        fparams = [p.strip() for p in (m_func_kw.group(1) or "").split(",") if p.strip()]
        fbody = m_func_kw.group(2).strip()
        ctx["functions"][name] = {"params": fparams, "body": fbody}
        ctx["vars"].pop(name, None)
        return (f"Function '{name}({', '.join(fparams)})' stored.", True)

    # 2. { body }
    if rhs.startswith("{") and rhs.endswith("}"):
        fbody = rhs[1:-1].strip()
        ctx["functions"][name] = {"params": [], "body": fbody}
        ctx["vars"].pop(name, None)
        return (f"Function '{name}()' stored.", True)

    # 3. (a, b) -> body
    m_arrow = re.match(r"^\(([^)]*)\)\s*->\s*(.+)$", rhs)
    if m_arrow:
        fparams = [p.strip() for p in m_arrow.group(1).split(",") if p.strip()]
        fbody = m_arrow.group(2).strip()
        ctx["functions"][name] = {"params": fparams, "body": fbody}
        ctx["vars"].pop(name, None)
        return (f"Function '{name}({', '.join(fparams)})' stored.", True)

    # 4. Quoted string literal
    if (rhs.startswith('"') and rhs.endswith('"')) or (rhs.startswith("'") and rhs.endswith("'")):
        val = rhs[1:-1] if rhs.startswith("'") else _expand_sigil_vars(rhs[1:-1], ctx)
        ctx["vars"][name] = val
        ctx["functions"].pop(name, None)
        return (f"{name} = {val}", True)

    # 5. Operator literal stored in variable
    if rhs in ("+", "-", "*", "/", "%", "^", "**", "==", "!=", "<", "<=", ">", ">=", "like", "~=", "and", "or", "not"):
        ctx["vars"][name] = rhs
        ctx["functions"].pop(name, None)
        return (f"{name} = {rhs}", True)

    # 6. Try evaluating math / IP / conditional expression if expression operators are present
    rhs_expanded = _expand_sigil_vars(rhs, ctx)
    if re.search(r"(\s[+\-*/%^]\s|==|!=|<=|>=|\slike\s|\sand\s|\sor\s|[()])", rhs_expanded):
        try:
            val, ok = eval_expr(rhs_expanded, ctx)
            if ok:
                ctx["vars"][name] = val
                ctx["functions"].pop(name, None)
                return (f"{name} = {val}", True)
        except Exception:
            pass

    # 7. Plain value or variable copy
    if rhs_expanded in ctx["vars"]:
        val = ctx["vars"][rhs_expanded]
    else:
        val = rhs_expanded
    ctx["vars"][name] = val
    ctx["functions"].pop(name, None)
    return (f"{name} = {val}", True)


def _invoke_stored_function(fn_name, fn_args, ctx):
    fn = ctx["functions"][fn_name]
    params = fn["params"]
    body = fn["body"]
    if params and len(fn_args) < len(params):
        return (
            f"Argument error: Function '{fn_name}' expects {len(params)} argument(s) ({', '.join(params)}), "
            f"got {len(fn_args)}.",
            False,
        )

    max_depth = int(ctx.get("settings", {}).get("max_recursion", "20"))
    depth = ctx.get("_call_depth", 0)
    if depth >= max_depth:
        return (f"Error: Maximum recursion depth ({max_depth}) exceeded calling '{fn_name}'.", False)

    saved_vars = dict(ctx["vars"])
    try:
        ctx["_call_depth"] = depth + 1
        for idx, pname in enumerate(params):
            ctx["vars"][pname] = fn_args[idx]
        for idx, aval in enumerate(fn_args, 1):
            ctx["vars"][str(idx)] = aval
        ctx["vars"]["*"] = " ".join(fn_args)
        return exec_line(body, ctx, print_output=False)
    finally:
        ctx["_call_depth"] = depth
        # Restore param/positional bindings while keeping intentional new vars? Keep clean scope:
        for pname in params:
            if pname in saved_vars:
                ctx["vars"][pname] = saved_vars[pname]
            else:
                ctx["vars"].pop(pname, None)
        for idx in range(1, len(fn_args) + 1):
            ctx["vars"].pop(str(idx), None)
        ctx["vars"].pop("*", None)


def _maybe_record_history(ctx, label, pre_snap):
    if pre_snap is None:
        return
    limit = int(ctx.get("settings", {}).get("version_history", "5"))
    if limit <= 0:
        return
    conn = ctx["conn"]
    cur_snap = capture_snapshot(conn, ctx["cwd"], ctx["vars"], ctx["functions"])
    if (
        cur_snap["cmd"] != pre_snap["cmd"]
        or cur_snap["files"] != pre_snap["files"]
        or cur_snap["vars"] != pre_snap["vars"]
        or cur_snap["functions"] != pre_snap["functions"]
    ):
        undo_stack = ctx.setdefault("undo_stack", [])
        undo_stack.append({"label": label, "snap": pre_snap})
        if len(undo_stack) > limit:
            del undo_stack[:-limit]
        ctx["redo_stack"] = []


def execute_command(raw, ctx, stdin=""):
    raw = raw.strip()
    if not raw:
        return ("", True)

    # Check direct assignment syntax first (e.g. main = 10.0.0.1)
    assign = _try_parse_assignment(raw)
    if assign:
        kind, vname, vparams, vrhs = assign
        if vname not in ctx["dispatch"]:
            return _assign_value(kind, vname, vparams, vrhs, ctx)

    try:
        qtokens = tokenize_with_quotes(raw)
    except ValueError as e:
        return (f"Syntax error: {e} (check for unclosed quotes).", False)

    if not qtokens:
        return ("", True)

    tokens = expand_tokens(qtokens, ctx)
    if tokens[0] in ("copy", "cut", "test", "calc", "if") and (tokens[0] in ("test", "calc", "if") or (">" in tokens and ">>" not in tokens)):
        cmd_tokens, outfile, append_mode, redir_err = tokens, None, False, None
    else:
        cmd_tokens, outfile, append_mode, redir_err = parse_redirection(tokens)

    if redir_err:
        return (redir_err, False)
    if not cmd_tokens:
        return ("Syntax error: missing command before redirection.", False)

    name = cmd_tokens[0]
    args = cmd_tokens[1:]
    dispatch = ctx["dispatch"]

    # Stored function call: `fn [args...]` or `call fn [args...]`
    if name == "call":
        if not args:
            return ("Argument error: 'call' expects a stored function name.\nUsage: call <func_name> [args...]", False)
        if args[0] not in ctx.get("functions", {}):
            return (f"Error: Stored function '{args[0]}' not found.", False)
        return _invoke_stored_function(args[0], args[1:], ctx)

    if name not in dispatch and name in ctx.get("functions", {}):
        return _invoke_stored_function(name, args, ctx)

    # If `name` is a variable holding an operator/command (e.g. op = +; op 5 3)
    if name not in dispatch and name in ctx.get("vars", {}):
        mapped = str(ctx["vars"][name])
        if mapped in dispatch:
            name = mapped

    if name not in dispatch:
        return (
            f"Error: '{name}' is not recognized as an internal or external command. Type 'help' for a list of commands.",
            False,
        )

    try:
        out, ok = dispatch[name](args, stdin, ctx)
    except SystemExit:
        raise
    except Exception as e:
        detail = f" ({type(e).__name__}: {e})" if ctx.get("settings", {}).get("error_detail") == "on" else f": {e}"
        return (f"Error in '{name}'{detail}", False)

    if outfile:
        conn = ctx["conn"]
        out_clean = outfile.strip('"')
        dest_dir = ctx["cwd"]
        dest_name = out_clean
        case_sensitive = ctx.get("settings", {}).get("case_sensitive", "on") == "on"
        overwrite = ctx.get("settings", {}).get("overwrite", "on") == "on"

        if "/" in out_clean:
            parent_path, dest_name = out_clean.rsplit("/", 1)
            resolved = resolve_path(conn, ctx["cwd"], parent_path or "/", case_sensitive=case_sensitive)
            if resolved is None:
                return (f"Redirection error: directory '{parent_path}' not found.", False)
            dest_dir = resolved
        if not dest_name:
            return ("Redirection error: invalid output filename.", False)

        new_text = out or ""
        existing = find_child(conn, dest_dir, dest_name, case_sensitive=case_sensitive)
        if append_mode:
            if existing and existing[1] == "file":
                prev = read_file_content(conn, existing[0])
                new_text = f"{prev}\n{new_text}" if prev else new_text
        elif existing and not overwrite:
            return (f"Redirection error: '{dest_name}' already exists (overwrite is off).", False)

        try:
            create_file_record(conn, dest_dir, dest_name, new_text)
        except ValueError as e:
            return (f"Redirection error: {e}", False)
        out = ""

    return (out, ok)


def run_pipeline(pipes, ctx):
    stdin = ""
    last_ok = True
    output = ""
    for part in pipes:
        if not part.strip():
            return ("Syntax error: empty command in pipeline near '|'.", False)
        out, ok = execute_command(part, ctx, stdin=stdin)
        last_ok = ok
        stdin = out or ""
        output = out or ""
    return output, last_ok


def _is_readonly_segment(seg):
    stripped = seg.strip()
    if _try_parse_assignment(stripped):
        return False
    if ">" in stripped:
        return False
    first = stripped.split(None, 1)[0] if stripped else ""
    return first in READONLY_CMDS


def exec_line(line, ctx, print_output=False):
    line = line.strip()
    if not line or line.startswith("#"):
        return ("", True)

    track_history = (
        ctx.get("settings", {}).get("auto_save_history", "on") == "on"
        and int(ctx.get("settings", {}).get("version_history", "5")) > 0
        and ctx.get("_call_depth", 0) == 0
        and not ctx.get("_in_exec_line", False)
    )

    safe = preprocess_escapes(line)
    segments = split_operators(safe)

    pre_snap = None
    if track_history and any(not _is_readonly_segment(s) for s, _ in segments if s):
        pre_snap = capture_snapshot(ctx["conn"], ctx["cwd"], ctx["vars"], ctx["functions"])

    outputs = []
    last_ok = True
    prev_flag = ctx.get("_in_exec_line", False)
    ctx["_in_exec_line"] = True
    try:
        for seg, op in segments:
            if not seg:
                if op in ("&&", "||"):
                    msg = f"Syntax error: unexpected operator '{op}' with missing command."
                    if print_output:
                        print(msg)
                    return (msg, False)
                continue

            pipes = [postprocess_escapes(p) for p in split_pipeline(seg)]
            out, ok = run_pipeline(pipes, ctx)
            if out:
                outputs.append(out)
                if print_output and ctx.get("settings", {}).get("echo", "on") == "on":
                    print(out)
            last_ok = ok
            ctx["last_status"] = 0 if ok else 1

            if op == "&&" and not last_ok:
                break
            if op == "||" and last_ok:
                break
    finally:
        ctx["_in_exec_line"] = prev_flag

    if pre_snap is not None:
        _maybe_record_history(ctx, line, pre_snap)

    return ("\n".join(outputs), last_ok)


def prompt(ctx):
    conn = ctx["conn"]
    cwd = ctx["cwd"]
    path = path_string(conn, cwd)
    vcc_info = get_enclosing_vcc(conn, cwd)
    vcc_name = vcc_info[1] if vcc_info else ""
    template = ctx.get("settings", {}).get("prompt", "RF:{path}> ")
    try:
        return template.format(
            path=path,
            cwd=path,
            vcc=vcc_name,
            user=ctx.get("settings", {}).get("user", "user"),
            time=datetime.datetime.now().strftime("%H:%M:%S"),
            status=ctx.get("last_status", 0),
        )
    except Exception:
        return f"RF:{path}> "


def _setup_readline(ctx):
    if readline is None:
        return
    try:
        readline.parse_and_bind("tab: complete")
    except Exception:
        pass

    def completer(text, state):
        buf = readline.get_line_buffer().lstrip()
        if " " not in buf:
            candidates = sorted(
                k for k in set(ctx["dispatch"].keys()) | set(ctx.get("functions", {}).keys())
                if k.startswith(text) and k not in {"+", "-", "*", "/", "%", "^", "&", "!"}
            )
        else:
            children = list_children(ctx["conn"], ctx["cwd"])
            names = [name for (_id, name, _t) in children] + list(ctx.get("vars", {}).keys())
            candidates = sorted(n for n in set(names) if n.startswith(text))
        if state < len(candidates):
            return candidates[state]
        return None

    try:
        readline.set_completer(completer)
    except Exception:
        pass


def create_context():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    conn = init()
    settings = load_all_settings(conn, DEFAULT_SETTINGS)

    home_path = settings.get("home_path", "/")
    case_sensitive = settings.get("case_sensitive", "on") == "on"
    cwd = resolve_path(conn, get_root_id(conn), home_path, case_sensitive=case_sensitive)
    if cwd is None:
        cwd = get_root_id(conn)

    commands_dir = os.path.join(base_dir, "commands")
    builtin_dispatch = load_commands_from_dir(commands_dir)

    pkg_dir = os.path.join(base_dir, settings.get("pkg_path", "pkg"))
    os.makedirs(pkg_dir, exist_ok=True)
    pkg_dispatch = load_commands_from_dir(pkg_dir)

    dispatch = {}
    dispatch.update(builtin_dispatch)
    dispatch.update(pkg_dispatch)

    ctx = {
        "conn": conn,
        "cwd": cwd,
        "dispatch": dispatch,
        "builtins": set(builtin_dispatch.keys()),
        "pkg_dir": pkg_dir,
        "base_dir": base_dir,
        "vars": {},
        "functions": {},
        "settings": settings,
        "clipboard": None,
        "undo_stack": [],
        "redo_stack": [],
        "last_status": 0,
    }
    ctx["exec_line"] = lambda line, print_output=False: exec_line(line, ctx, print_output=print_output)
    return ctx


def main():
    _enable_ansi_on_windows()
    ctx = create_context()
    _setup_readline(ctx)

    print("Radiant Interpreter RFLang 1.3 Terminal")
    print("Type 'help' to list commands, 'help <command>' for detailed argument help, or 'exit' to quit.")
    while True:
        try:
            line = input(prompt(ctx))
        except (EOFError, KeyboardInterrupt):
            print("\nExiting RFLang.")
            break

        line = line.strip()
        if not line:
            continue

        try:
            exec_line(line, ctx, print_output=True)
        except SystemExit:
            print("Exiting RFLang.")
            break


if __name__ == "__main__":
    main()
