import re

from commands.rfmath import eval_expr
from db import create_vcc, path_string

DEFINED = {"vars": {}, "envs": {}, "vcc": {}}


def run(args, stdin, ctx):
    if not args:
        return (
            "Error: Missing arguments for 'define'.\n"
            "Usage:\n"
            "  define -v <key>=<value>         Define a variable (or expression like main + 1)\n"
            "  define -fn <name> = <command>   Store a reusable function in a variable\n"
            "  define -env <name>              Create a virtual environment\n"
            "  define -vcc <name>              Create a Virtual Computer Copy (VCC) in current directory",
            False,
        )

    param = args[0]
    valid_params = ("-v", "-fn", "-env", "-vcc")
    if param not in valid_params:
        return (
            f"Argument error: Unknown parameter '{param}'. Expected one of: {', '.join(valid_params)}.\n"
            "Usage: define <-v|-fn|-env|-vcc> <value>",
            False,
        )

    if len(args) < 2:
        examples = {
            "-v": "define -v main=10.0.0.1",
            "-fn": "define -fn pingmain = request main -n 2",
            "-env": "define -env myenv",
            "-vcc": "define -vcc my_pc",
        }
        return (
            f"Argument error: Missing value after '{param}'.\n"
            f"Example: {examples[param]}",
            False,
        )

    if param == "-v":
        expr = " ".join(args[1:])
        if "=" not in expr:
            return ("Argument error: '-v' requires '<key>=<value>' format (e.g. define -v main=10.0.0.1).", False)
        key, val = expr.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key or any(c.isspace() for c in key):
            return ("Argument error: Variable name cannot be empty or contain spaces.", False)
        if re.search(r"(\s[+\-*/%^]\s|==|!=|<=|>=|\slike\s|\sand\s|\sor\s|[()])", val):
            try:
                eval_val, ok = eval_expr(val, ctx)
                if ok:
                    val = eval_val
            except Exception:
                pass
        DEFINED["vars"][key] = val
        ctx.setdefault("vars", {})[key] = val
        ctx.get("functions", {}).pop(key, None)
        return (f"Variable '{key}' set to '{val}'.", True)

    if param == "-fn":
        expr = " ".join(args[1:])
        if "=" not in expr:
            return ("Argument error: '-fn' requires '<name>=<body>' or '<name>(p1, p2)=<body>'.", False)
        lhs, body = expr.split("=", 1)
        lhs = lhs.strip()
        body = body.strip()
        if (body.startswith("{") and body.endswith("}")) or (body.startswith('"') and body.endswith('"')):
            body = body[1:-1].strip()
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)(?:\(([^)]*)\))?$", lhs)
        if not m or not body:
            return ("Argument error: Invalid function definition. Example: define -fn greet(x) = echo Hello $x", False)
        fn_name = m.group(1)
        params = [p.strip() for p in (m.group(2) or "").split(",") if p.strip()]
        if fn_name in ctx.get("builtins", set()):
            return (f"Error: '{fn_name}' is a built-in command and cannot be overwritten.", False)
        ctx.setdefault("functions", {})[fn_name] = {"params": params, "body": body}
        ctx.get("vars", {}).pop(fn_name, None)
        return (f"Function '{fn_name}({', '.join(params)})' stored.", True)

    if len(args) > 2:
        return (
            f"Argument error: '{param}' expects a single <name>, got {len(args) - 1} arguments.",
            False,
        )

    name = args[1].strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        return (f"Argument error: Invalid name '{name}'. Cannot be empty, '.', '..', or contain slashes.", False)

    if param == "-env":
        DEFINED["envs"][name] = {}
        return (f"Virtual environment '{name}' created.", True)

    if param == "-vcc":
        conn = ctx["conn"]
        cwd = ctx["cwd"]
        try:
            vcc_id = create_vcc(conn, cwd, name)
        except ValueError as e:
            return (f"Error: {e}", False)
        DEFINED["vcc"][name] = {"id": vcc_id, "fs": {}}
        cwd_path = path_string(conn, cwd)
        return (f"Virtual Computer Copy '{name}' created in {cwd_path} (visible in 'list dir').", True)


def register():
    return {"define": run}
