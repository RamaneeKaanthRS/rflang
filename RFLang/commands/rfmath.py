# commands/rf_math.py
# RFLang math: operators + calc command (safe version)

def to_num(val):
    try:
        return int(val)
    except ValueError:
        try:
            return float(val)
        except ValueError:
            raise ValueError(f"Invalid number: '{val}'")

# ---------------- Parser ----------------
def eval_expr(expr, ctx):
    while "(" in expr:
        start = expr.rfind("(")
        end = expr.find(")", start)
        if end == -1:
            raise ValueError("Mismatched parentheses in expression")
        inner = expr[start + 1:end]
        result, _ = run_expr(inner.strip(), ctx)
        expr = expr[:start] + result + expr[end + 1:]
    return run_expr(expr.strip(), ctx)

def run_expr(expr, ctx):
    parts = expr.split()
    if not parts:
        return ("", False)

    cmd, args = parts[0], parts[1:]

    op_map = {
        "+": "add", "add": "add",
        "-": "sub", "sub": "sub",
        "*": "mul", "mul": "mul",
        "/": "div", "div": "div",
        "%": "mod", "mod": "mod",
        "^": "pow", "pow": "pow",
        "&": "and", "and": "and",
        "or": "or",
        "!": "not", "not": "not"
    }

    if cmd in op_map:
        cmd = op_map[cmd]

    if cmd in ctx["dispatch"]:
        try:
            return ctx["dispatch"][cmd](args, None, ctx)
        except Exception as e:
            return (f"Math Error in '{cmd}': {e.__class__.__name__} - {e}", False)
    else:
        return (f"Unknown operator: {cmd}", False)

# ---------------- Operator Functions (Safe) ----------------
def cmd_add(args, stdin, ctx):
    if len(args) < 2: return ("Error: add needs 2 numbers", False)
    try: return (str(to_num(args[0]) + to_num(args[1])), True)
    except Exception as e: return (f"Add Error: {e}", False)

def cmd_sub(args, stdin, ctx):
    if len(args) < 2: return ("Error: sub needs 2 numbers", False)
    try: return (str(to_num(args[0]) - to_num(args[1])), True)
    except Exception as e: return (f"Sub Error: {e}", False)

def cmd_mul(args, stdin, ctx):
    if len(args) < 2: return ("Error: mul needs 2 numbers", False)
    try: return (str(to_num(args[0]) * to_num(args[1])), True)
    except Exception as e: return (f"Mul Error: {e}", False)

def cmd_div(args, stdin, ctx):
    if len(args) < 2: return ("Error: div needs 2 numbers", False)
    try:
        b = to_num(args[1])
        if b == 0: return ("Error: division by zero", False)
        return (str(to_num(args[0]) / b), True)
    except Exception as e: return (f"Div Error: {e}", False)

def cmd_mod(args, stdin, ctx):
    if len(args) < 2: return ("Error: mod needs 2 numbers", False)
    try:
        b = to_num(args[1])
        if b == 0: return ("Error: modulo by zero", False)
        return (str(to_num(args[0]) % b), True)
    except Exception as e: return (f"Mod Error: {e}", False)

def cmd_pow(args, stdin, ctx):
    if len(args) < 2: return ("Error: pow needs 2 numbers", False)
    try: return (str(to_num(args[0]) ** to_num(args[1])), True)
    except Exception as e: return (f"Pow Error: {e}", False)

def cmd_and(args, stdin, ctx):
    if len(args) < 2: return ("Error: and needs 2 values", False)
    try: return (str(int(bool(to_num(args[0])) and bool(to_num(args[1])))), True)
    except Exception as e: return (f"And Error: {e}", False)

def cmd_or(args, stdin, ctx):
    if len(args) < 2: return ("Error: or needs 2 values", False)
    try: return (str(int(bool(to_num(args[0])) or bool(to_num(args[1])))), True)
    except Exception as e: return (f"Or Error: {e}", False)

def cmd_not(args, stdin, ctx):
    if len(args) < 1: return ("Error: not needs 1 value", False)
    try: return (str(int(not bool(to_num(args[0])))), True)
    except Exception as e: return (f"Not Error: {e}", False)

# ---------------- Real Command ----------------
def cmd_calc(args, stdin, ctx):
    if not args:
        return ("Usage: calc <expression>", False)
    expr = " ".join(args)
    try:
        result, _ = eval_expr(expr, ctx)
        return (result, True)
    except Exception as e:
        return (f"Calc Error: {e.__class__.__name__} - {e}", False)

# ---------------- Registration ----------------
def register():
    return {
        "calc": cmd_calc,
        "add": cmd_add, "+": cmd_add,
        "sub": cmd_sub, "-": cmd_sub,
        "mul": cmd_mul, "*": cmd_mul,
        "div": cmd_div, "/": cmd_div,
        "mod": cmd_mod, "%": cmd_mod,
        "pow": cmd_pow, "^": cmd_pow,
        "and": cmd_and, "&": cmd_and,
        "or": cmd_or,
        "not": cmd_not, "!": cmd_not,
    }
