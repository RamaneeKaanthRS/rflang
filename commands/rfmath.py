# commands/rfmath.py
# RFLang math, IP arithmetic, operators, conditionals, and expression evaluation.

import fnmatch
import ipaddress
import re


def try_ip(val):
    if isinstance(val, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return val
    if isinstance(val, str):
        s = val.strip()
        if "." in s or ":" in s:
            try:
                return ipaddress.ip_address(s)
            except ValueError:
                return None
    return None


def to_val(raw):
    """Convert raw token/string into IP address, int, float, bool, or string."""
    if isinstance(raw, (int, float, bool, ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return raw
    s = str(raw).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    ip = try_ip(s)
    if ip is not None:
        return ip
    if s.lower() == "true":
        return True
    if s.lower() == "false":
        return False
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def to_num(val):
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, (int, float)):
        return val
    try:
        return int(val)
    except ValueError:
        try:
            return float(val)
        except ValueError:
            raise ValueError(f"Invalid number: '{val}'")


def format_val(val):
    if isinstance(val, bool):
        return "True" if val else "False"
    if isinstance(val, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return str(val)
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def op_add(a, b):
    va, vb = to_val(a), to_val(b)
    if isinstance(va, (ipaddress.IPv4Address, ipaddress.IPv6Address)) and isinstance(vb, int) and not isinstance(vb, bool):
        return va + vb
    if isinstance(vb, (ipaddress.IPv4Address, ipaddress.IPv6Address)) and isinstance(va, int) and not isinstance(va, bool):
        return vb + va
    if isinstance(va, str) or isinstance(vb, str):
        return f"{format_val(va)}{format_val(vb)}"
    return to_num(va) + to_num(vb)


def op_sub(a, b):
    va, vb = to_val(a), to_val(b)
    if isinstance(va, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        if isinstance(vb, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
            return int(va) - int(vb)
        if isinstance(vb, int) and not isinstance(vb, bool):
            return va - vb
    return to_num(va) - to_num(vb)


def op_mul(a, b):
    va, vb = to_val(a), to_val(b)
    if isinstance(va, str) and isinstance(vb, int):
        return va * vb
    return to_num(va) * to_num(vb)


def op_div(a, b):
    nb = to_num(to_val(b))
    if nb == 0:
        raise ZeroDivisionError("division by zero")
    return to_num(to_val(a)) / nb


def op_mod(a, b):
    nb = to_num(to_val(b))
    if nb == 0:
        raise ZeroDivisionError("modulo by zero")
    return to_num(to_val(a)) % nb


def op_pow(a, b):
    return to_num(to_val(a)) ** to_num(to_val(b))


def _compare_pair(a, b):
    va, vb = to_val(a), to_val(b)
    if isinstance(va, (ipaddress.IPv4Address, ipaddress.IPv6Address)) and isinstance(vb, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return int(va), int(vb)
    if isinstance(va, (int, float)) and not isinstance(va, bool) and isinstance(vb, (int, float)) and not isinstance(vb, bool):
        return va, vb
    return format_val(va), format_val(vb)


def op_like(a, b):
    sa, sb = format_val(to_val(a)), format_val(to_val(b))
    return fnmatch.fnmatchcase(sa, sb)


def _truthy(val):
    v = to_val(val)
    if isinstance(v, str):
        return v not in ("", "0", "False", "false", "None")
    return bool(v)


# ---------------- Infix & Prefix Expression Parser ----------------
_TOK_RE = re.compile(
    r'\s*('
    r'"[^"]*"|\'[^\']*\'|'
    r'==|!=|<=|>=|~=|\&\&|\|\||'
    r'\*\*[A-Za-z0-9_.:*?\[\]-]*|'
    r'\*[A-Za-z_.?][A-Za-z0-9_.:*?\[\]-]*|'
    r'[+\-*/%^()<>!]|'
    r'[A-Za-z0-9_.:?\[\]-]+'
    r')'
)


def _tokenize_expr(expr):
    tokens = []
    pos = 0
    while pos < len(expr):
        if expr[pos].isspace():
            pos += 1
            continue
        m = _TOK_RE.match(expr, pos)
        if not m:
            raise ValueError(f"Unexpected character '{expr[pos]}' in expression.")
        tokens.append(m.group(1))
        pos = m.end()
    return tokens


def _resolve_var_token(tok, ctx):
    if ctx is None:
        return tok
    vars_dict = ctx.get("vars", {})
    if tok.startswith("%") and tok.endswith("%") and len(tok) > 2:
        name = tok[1:-1]
        return vars_dict.get(name, tok)
    if tok.startswith("$") and len(tok) > 1:
        name = tok[2:-1] if tok.startswith("${") and tok.endswith("}") else tok[1:]
        return vars_dict.get(name, tok)
    if tok in vars_dict:
        return vars_dict[tok]
    return tok


class _ExprParser:
    def __init__(self, tokens, ctx):
        self.tokens = [_resolve_var_token(t, ctx) for t in tokens]
        self.pos = 0
        self.ctx = ctx

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self):
        if not self.tokens:
            raise ValueError("Empty expression")
        # Check prefix command style: e.g. `add 2 3` or `+ 2 3`
        prefix_ops = {"add", "sub", "mul", "div", "mod", "pow", "and", "or", "not"}
        if self.tokens[0] in prefix_ops:
            return self._eval_prefix()
        res = self.parse_or()
        if self.pos < len(self.tokens):
            raise ValueError(f"Unexpected token '{self.tokens[self.pos]}'")
        return res

    def _eval_prefix(self):
        op = self.consume()
        args = []
        while self.pos < len(self.tokens):
            if self.peek() == "(":
                self.consume()
                inner_tokens = []
                depth = 1
                while self.pos < len(self.tokens) and depth > 0:
                    t = self.consume()
                    if t == "(":
                        depth += 1
                    elif t == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    inner_tokens.append(t)
                if depth != 0:
                    raise ValueError("Mismatched parentheses in expression")
                args.append(_ExprParser(inner_tokens, None).parse())
            else:
                args.append(to_val(self.consume()))
        if op == "not":
            if len(args) != 1:
                raise ValueError(f"'not' expects 1 argument, got {len(args)}")
            return not _truthy(args[0])
        if len(args) != 2:
            raise ValueError(f"'{op}' expects 2 arguments, got {len(args)}")
        a, b = args
        if op == "add":
            return op_add(a, b)
        if op == "sub":
            return op_sub(a, b)
        if op == "mul":
            return op_mul(a, b)
        if op == "div":
            return op_div(a, b)
        if op == "mod":
            return op_mod(a, b)
        if op == "pow":
            return op_pow(a, b)
        if op == "and":
            return _truthy(a) and _truthy(b)
        if op == "or":
            return _truthy(a) or _truthy(b)
        raise ValueError(f"Unknown operator '{op}'")

    def parse_or(self):
        left = self.parse_and()
        while self.peek() in ("or", "||"):
            self.consume()
            right = self.parse_and()
            left = _truthy(left) or _truthy(right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek() in ("and", "&&"):
            self.consume()
            right = self.parse_not()
            left = _truthy(left) and _truthy(right)
        return left

    def parse_not(self):
        if self.peek() in ("not", "!"):
            self.consume()
            return not _truthy(self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        cmp_ops = {"==", "!=", "<", "<=", ">", ">=", "like", "~=", "in"}
        while self.peek() in cmp_ops:
            op = self.consume()
            if op in ("like", "~="):
                # Allow wildcard tokens like '*', '*.rfe', 'file*.txt'
                parts = []
                stop_toks = {None, "and", "or", "&&", "||", ")", "==", "!=", "<", "<=", ">", ">=", "like", "~=", "in"}
                while self.peek() not in stop_toks:
                    parts.append(format_val(to_val(self.consume())))
                if not parts:
                    raise ValueError(f"Expected pattern after '{op}'")
                right = "".join(parts)
                left = op_like(left, right)
            elif op == "in":
                right = self.parse_add()
                left = format_val(to_val(left)) in format_val(to_val(right))
            else:
                right = self.parse_add()
                ca, cb = _compare_pair(left, right)
                if op == "==":
                    left = ca == cb
                elif op == "!=":
                    left = ca != cb
                elif op == "<":
                    left = ca < cb
                elif op == "<=":
                    left = ca <= cb
                elif op == ">":
                    left = ca > cb
                elif op == ">=":
                    left = ca >= cb
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek() in ("+", "-"):
            op = self.consume()
            right = self.parse_mul()
            left = op_add(left, right) if op == "+" else op_sub(left, right)
        return left

    def parse_mul(self):
        left = self.parse_pow()
        while self.peek() in ("*", "/", "%"):
            op = self.consume()
            right = self.parse_pow()
            if op == "*":
                left = op_mul(left, right)
            elif op == "/":
                left = op_div(left, right)
            else:
                left = op_mod(left, right)
        return left

    def parse_pow(self):
        left = self.parse_atom()
        if self.peek() in ("^", "**"):
            self.consume()
            right = self.parse_pow()
            return op_pow(left, right)
        return left

    def parse_atom(self):
        tok = self.peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self.consume()
            val = self.parse_or()
            if self.peek() != ")":
                raise ValueError("Mismatched parentheses: missing ')'")
            self.consume()
            return val
        if tok == "-":
            self.consume()
            return -to_num(self.parse_atom())
        self.consume()
        return to_val(tok)


def eval_expr(expr, ctx=None):
    tokens = _tokenize_expr(expr)
    if not tokens:
        raise ValueError("Empty expression")
    result = _ExprParser(tokens, ctx).parse()
    return format_val(result), True


def eval_condition(expr, ctx=None):
    tokens = _tokenize_expr(expr)
    if not tokens:
        raise ValueError("Empty condition")
    result = _ExprParser(tokens, ctx).parse()
    return _truthy(result)


# ---------------- Operator Commands ----------------
def _binary_cmd(op_name, args, fn):
    if len(args) != 2:
        return (f"Argument error: '{op_name}' expects exactly 2 operands, got {len(args)}. Usage: {op_name} <a> <b>", False)
    try:
        return (format_val(fn(args[0], args[1])), True)
    except ZeroDivisionError:
        return (f"Math error: Division/modulo by zero in '{op_name}'.", False)
    except ValueError as e:
        return (f"Argument error: {e}", False)
    except Exception as e:
        return (f"Math error in '{op_name}': {e}", False)


def cmd_add(args, stdin, ctx):
    return _binary_cmd("add", args, op_add)


def cmd_sub(args, stdin, ctx):
    return _binary_cmd("sub", args, op_sub)


def cmd_mul(args, stdin, ctx):
    return _binary_cmd("mul", args, op_mul)


def cmd_div(args, stdin, ctx):
    return _binary_cmd("div", args, op_div)


def cmd_mod(args, stdin, ctx):
    return _binary_cmd("mod", args, op_mod)


def cmd_pow(args, stdin, ctx):
    return _binary_cmd("pow", args, op_pow)


def cmd_and(args, stdin, ctx):
    return _binary_cmd("and", args, lambda a, b: int(_truthy(a) and _truthy(b)))


def cmd_or(args, stdin, ctx):
    return _binary_cmd("or", args, lambda a, b: int(_truthy(a) or _truthy(b)))


def cmd_not(args, stdin, ctx):
    if len(args) != 1:
        return (f"Argument error: 'not' expects exactly 1 value, got {len(args)}. Usage: not <val>", False)
    return (str(int(not _truthy(args[0]))), True)


def cmd_calc(args, stdin, ctx):
    if not args:
        return (
            "Argument error: Missing expression.\n"
            "Usage: calc <expression>  (e.g. calc 10 + 5, calc main + 1, calc add 2 (mul 3 4))",
            False,
        )
    expr = " ".join(args)
    try:
        return eval_expr(expr, ctx)
    except ZeroDivisionError:
        return ("Math error: Division or modulo by zero.", False)
    except Exception as e:
        return (f"Calc error: {e}", False)


def cmd_test(args, stdin, ctx):
    if not args:
        return ("Argument error: Missing condition.\nUsage: test <condition>  (e.g. test x > 5, test file like *.rfe)", False)
    expr = " ".join(args)
    try:
        res = eval_condition(expr, ctx)
        return ("True" if res else "False", res)
    except Exception as e:
        return (f"Condition error: {e}", False)


def cmd_if(args, stdin, ctx):
    if not args or "then" not in args:
        return (
            "Argument error: Invalid 'if' syntax.\n"
            "Usage: if <condition> then <command> [else <command>]",
            False,
        )
    then_idx = args.index("then")
    cond_tokens = args[:then_idx]
    if not cond_tokens:
        return ("Argument error: Missing condition before 'then'.", False)

    if "else" in args[then_idx + 1 :]:
        else_rel = args[then_idx + 1 :].index("else")
        else_idx = then_idx + 1 + else_rel
        then_tokens = args[then_idx + 1 : else_idx]
        else_tokens = args[else_idx + 1 :]
        if not else_tokens:
            return ("Argument error: Missing command after 'else'.", False)
    else:
        then_tokens = args[then_idx + 1 :]
        else_tokens = []

    if not then_tokens:
        return ("Argument error: Missing command after 'then'.", False)

    try:
        cond_ok = eval_condition(" ".join(cond_tokens), ctx)
    except Exception as e:
        return (f"Condition error in 'if': {e}", False)

    chosen = then_tokens if cond_ok else else_tokens
    if not chosen:
        return ("", True)

    cmd_line = " ".join(chosen)
    if "exec_line" in ctx and callable(ctx["exec_line"]):
        return ctx["exec_line"](cmd_line, print_output=False)
    return (cmd_line, True)


def register():
    return {
        "calc": cmd_calc,
        "test": cmd_test,
        "if": cmd_if,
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
