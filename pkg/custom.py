# pkg/custom.py
# Custom command builder package for RFLang.
# Provides a standard template structure with optional ARGUMENTS + core() function.

import importlib.util
import inspect
import os
import re
import sys

from commands._ui import select_option

CUSTOM_CMDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom_cmds")

USAGE = (
    "Usage:\n"
    "  custom template [name]                 Show the basic custom command template\n"
    "  custom create <name> [-core|-args a,b] Create a new custom command from template\n"
    "  custom list                            List all custom commands\n"
    "  custom edit <name>                     Edit a custom command in unive and reload\n"
    "  custom reload [name]                   Reload custom command(s) into terminal\n"
    "  custom delete <name>                   Delete a custom command"
)


def render_template(cmd_name="mycmd", description=None, arguments=None, core_body=None):
    """Render the standard custom command template."""
    desc = description or f"Custom command '{cmd_name}'"
    if arguments:
        arg_lines = ["ARGUMENTS = {"]
        for key, spec in arguments.items():
            arg_lines.append(f"    {key!r}: {spec!r},")
        arg_lines.append("}")
        args_block = "\n".join(arg_lines)
    else:
        args_block = (
            "ARGUMENTS = {\n"
            "    # Define arguments here (e.g. 'target': {'required': True, 'help': 'Target name'}).\n"
            "    # Leave empty ({}) so the command takes NO arguments and depends only on core().\n"
            "}"
        )

    if core_body:
        indented_body = "\n".join(f"    {line}" for line in core_body)
    elif arguments:
        indented_body = (
            f"    return (f\"[{cmd_name}] executed with arguments: {{args}}\", True)"
        )
    else:
        indented_body = f"    return (\"[{cmd_name}] executed (core only)\", True)"

    if arguments:
        core_sig = "def core(args, ctx=None):"
    else:
        core_sig = "def core():"

    return f'''"""Custom RFLang command: {cmd_name}"""

COMMAND_NAME = {cmd_name!r}
DESCRIPTION = {desc!r}

# --- FUNCTION ARGUMENTS ---
# If anything is defined under ARGUMENTS, the command accepts & validates those arguments.
# If ARGUMENTS is empty, the created command takes no arguments and depends only on core().
{args_block}


# --- CORE FUNCTION ---
{core_sig}
{indented_body}
'''


def _format_arg_usage(cmd_name, arguments):
    parts = [cmd_name]
    for key, spec in arguments.items():
        spec = spec if isinstance(spec, dict) else {}
        required = spec.get("required", not key.startswith("-"))
        is_flag = spec.get("flag", False)
        if key.startswith("-"):
            token = key if is_flag else f"{key} <val>"
        else:
            token = f"<{key}>"
        parts.append(token if required else f"[{token}]")
    return " ".join(parts)


def _parse_defined_args(cmd_name, raw_args, arguments):
    """Parse and validate `raw_args` against the module's `ARGUMENTS` definition."""
    positional_specs = []
    option_specs = {}
    for key, spec in arguments.items():
        cfg = dict(spec) if isinstance(spec, dict) else {}
        if key.startswith("-"):
            option_specs[key] = cfg
        else:
            positional_specs.append((key, cfg))

    parsed = {}
    # Set defaults
    for key, spec in arguments.items():
        cfg = spec if isinstance(spec, dict) else {}
        if "default" in cfg:
            parsed[key] = cfg["default"]
        elif cfg.get("flag", False):
            parsed[key] = False

    positional_vals = []
    i = 0
    while i < len(raw_args):
        tok = raw_args[i]
        if tok.startswith("-"):
            if tok not in option_specs:
                valid = ", ".join(option_specs.keys()) or "(none)"
                return None, (
                    f"Argument error: Unknown option '{tok}' for '{cmd_name}'. Valid options: {valid}\n"
                    f"Usage: {_format_arg_usage(cmd_name, arguments)}"
                )
            cfg = option_specs[tok]
            if cfg.get("flag", False):
                parsed[tok] = True
                i += 1
            else:
                if i + 1 >= len(raw_args):
                    return None, (
                        f"Argument error: Missing value after option '{tok}'.\n"
                        f"Usage: {_format_arg_usage(cmd_name, arguments)}"
                    )
                parsed[tok] = raw_args[i + 1]
                i += 2
        else:
            positional_vals.append(tok)
            i += 1

    if len(positional_vals) > len(positional_specs):
        return None, (
            f"Argument error: '{cmd_name}' accepts at most {len(positional_specs)} positional argument(s), "
            f"got {len(positional_vals)}.\n"
            f"Usage: {_format_arg_usage(cmd_name, arguments)}"
        )

    for idx, (pkey, pcfg) in enumerate(positional_specs):
        if idx < len(positional_vals):
            parsed[pkey] = positional_vals[idx]
        elif pcfg.get("required", "default" not in pcfg) and pkey not in parsed:
            return None, (
                f"Argument error: Missing required argument '<{pkey}>' for '{cmd_name}'.\n"
                f"Usage: {_format_arg_usage(cmd_name, arguments)}"
            )

    for okey, ocfg in option_specs.items():
        if ocfg.get("required", False) and okey not in parsed:
            return None, (
                f"Argument error: Missing required option '{okey}' for '{cmd_name}'.\n"
                f"Usage: {_format_arg_usage(cmd_name, arguments)}"
            )

    return parsed, None


def _build_command_callable(mod, filepath):
    """Wrap a custom command module's `ARGUMENTS` and `core()` into an RFLang command handler."""
    cmd_name = getattr(mod, "COMMAND_NAME", os.path.splitext(os.path.basename(filepath))[0])
    arguments = getattr(mod, "ARGUMENTS", None) or {}
    core_fn = getattr(mod, "core", None)
    if not callable(core_fn):
        raise ValueError(f"Custom command '{cmd_name}' must define a callable core() function.")

    def handler(args, stdin, ctx):
        # Re-read module attributes so live state matches loaded definition
        if not arguments:
            # No arguments defined -> depends ONLY on core function
            if args:
                return (
                    f"Argument error: '{cmd_name}' takes no arguments (depends only on core function).",
                    False,
                )
            sig = inspect.signature(core_fn)
            params = list(sig.parameters.values())
            if not params:
                res = core_fn()
            elif len(params) == 1 and params[0].name == "ctx":
                res = core_fn(ctx)
            else:
                res = core_fn()
        else:
            parsed, err = _parse_defined_args(cmd_name, args, arguments)
            if err:
                return (err, False)
            sig = inspect.signature(core_fn)
            params = [
                p for p in sig.parameters.values()
                if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
            ]
            param_names = [p.name for p in params]
            if set(param_names) >= {"args", "stdin", "ctx"}:
                res = core_fn(args=parsed, stdin=stdin, ctx=ctx)
            elif set(param_names) >= {"args", "ctx"}:
                res = core_fn(parsed, ctx)
            elif param_names == ["args"]:
                res = core_fn(parsed)
            elif not param_names:
                res = core_fn()
            else:
                kwargs = {}
                for pname in param_names:
                    if pname == "ctx":
                        kwargs["ctx"] = ctx
                    elif pname == "stdin":
                        kwargs["stdin"] = stdin
                    elif pname in parsed:
                        kwargs[pname] = parsed[pname]
                res = core_fn(**kwargs)

        if isinstance(res, tuple) and len(res) == 2:
            return (str(res[0]) if res[0] is not None else "", bool(res[1]))
        if res is None:
            return ("", True)
        return (str(res), True)

    desc = getattr(mod, "DESCRIPTION", f"Custom command '{cmd_name}'")
    if arguments:
        arg_lines = []
        for akey, aspec in arguments.items():
            cfg = aspec if isinstance(aspec, dict) else {}
            req = "Required" if cfg.get("required", not akey.startswith("-")) else "Optional"
            extra = f", default={cfg['default']!r}" if "default" in cfg else ""
            ahelp = cfg.get("help", "")
            arg_lines.append(f"    {akey:<16} ({req}{extra}) {ahelp}".rstrip())
        handler.__doc__ = (
            f"{desc}\n"
            f"  Usage: {_format_arg_usage(cmd_name, arguments)}\n"
            f"  Arguments:\n" + "\n".join(arg_lines)
        )
    else:
        handler.__doc__ = f"{desc}\n  Usage: {cmd_name}\n  Arguments:\n    None (depends only on core function)."
    return cmd_name, handler


def load_single_custom_command(filepath):
    """Load one custom command .py file and return (cmd_name, callable, metadata)."""
    mod_name = f"rflang_custom_{os.path.splitext(os.path.basename(filepath))[0]}"
    spec = importlib.util.spec_from_file_location(mod_name, filepath)
    if not spec or not spec.loader:
        raise ImportError(f"Cannot load module from {filepath}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cmd_name, handler = _build_command_callable(mod, filepath)
    arguments = getattr(mod, "ARGUMENTS", None) or {}
    meta = {
        "name": cmd_name,
        "description": getattr(mod, "DESCRIPTION", ""),
        "has_args": bool(arguments),
        "arg_names": list(arguments.keys()),
        "path": filepath,
    }
    return cmd_name, handler, meta


def load_all_custom_commands():
    """Scan pkg/custom_cmds/ and return ({name: handler}, [meta, ...])."""
    os.makedirs(CUSTOM_CMDS_DIR, exist_ok=True)
    handlers = {}
    metas = []
    for fname in sorted(os.listdir(CUSTOM_CMDS_DIR)):
        if not fname.endswith(".py") or fname.startswith("_"):
            continue
        fpath = os.path.join(CUSTOM_CMDS_DIR, fname)
        try:
            cmd_name, handler, meta = load_single_custom_command(fpath)
            handlers[cmd_name] = handler
            metas.append(meta)
        except Exception as e:
            print(f"[custom] Failed to load '{fname}': {e}")
    return handlers, metas


def _interactive_create(name):
    print(f"Building custom command '{name}' from template...")
    desc = input(f"Description [Custom command '{name}']: ").strip() or f"Custom command '{name}'"

    mode = select_option(
        f"Does '{name}' take arguments?",
        [
            ("No arguments (depends only on core function)", "core_only"),
            ("Yes, define arguments under ARGUMENTS", "with_args"),
        ],
        allow_cancel=True,
    )
    if mode is None:
        return None

    arguments = {}
    if mode == "with_args":
        print("Define arguments (leave name blank and press Enter when done):")
        while True:
            arg_name = input("  Argument name (e.g. 'target' or '--flag'): ").strip()
            if not arg_name:
                break
            req_ans = input("    Required? (Y/n): ").strip().lower()
            required = req_ans != "n"
            help_text = input("    Help description (optional): ").strip()
            spec = {"required": required}
            if arg_name.startswith("-"):
                is_flag = input("    Boolean flag without value? (y/N): ").strip().lower() == "y"
                if is_flag:
                    spec["flag"] = True
                    spec["required"] = False
            if not required and not spec.get("flag"):
                default_val = input("    Default value (optional): ").strip()
                if default_val:
                    spec["default"] = default_val
            if help_text:
                spec["help"] = help_text
            arguments[arg_name] = spec

    print("Enter core function Python body lines (type 'END' on its own line, or press Enter for starter body):")
    body_lines = []
    first = input("  >>> ")
    if first.strip():
        if first.strip() != "END":
            body_lines.append(first)
            while True:
                nxt = input("  ... ")
                if nxt.strip() == "END":
                    break
                body_lines.append(nxt)

    return render_template(name, description=desc, arguments=arguments, core_body=body_lines or None)


def _cmd_create(args, ctx):
    if not args:
        return (
            "Argument error: Missing custom command name.\n"
            "Usage: custom create <name> [-core | -args <a,b,...>]",
            False,
        )

    name = args[0]
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", name):
        return (f"Argument error: Invalid command name '{name}'. Use letters, digits, '_' or '-'.", False)

    builtins = ctx.get("builtins", set())
    if name in builtins or name == "custom":
        return (f"Error: Cannot overwrite built-in command '{name}'.", False)

    os.makedirs(CUSTOM_CMDS_DIR, exist_ok=True)
    target_path = os.path.join(CUSTOM_CMDS_DIR, f"{name}.py")

    flags = args[1:]
    arguments = None
    core_only_flag = False
    i = 0
    while i < len(flags):
        tok = flags[i]
        if tok == "-core":
            core_only_flag = True
            i += 1
        elif tok == "-args":
            if i + 1 >= len(flags):
                return ("Argument error: Missing comma-separated argument names after '-args'.", False)
            raw_list = [a.strip() for a in flags[i + 1].split(",") if a.strip()]
            if not raw_list:
                return ("Argument error: '-args' requires at least one argument name.", False)
            arguments = {a: {"required": not a.startswith("-"), "help": f"Argument {a}"} for a in raw_list}
            i += 2
        else:
            return (
                f"Argument error: Unknown option '{tok}'.\n"
                "Usage: custom create <name> [-core | -args <a,b,...>]",
                False,
            )

    if core_only_flag and arguments is not None:
        return ("Argument error: Cannot combine '-core' and '-args'.", False)

    if not flags and sys.stdin.isatty():
        source = _interactive_create(name)
        if source is None:
            return ("Custom command creation cancelled.", False)
    else:
        source = render_template(name, arguments=arguments)

    with open(target_path, "w", encoding="utf-8") as f:
        f.write(source)

    try:
        cmd_name, handler, meta = load_single_custom_command(target_path)
        ctx["dispatch"][cmd_name] = handler
    except Exception as e:
        return (f"Created '{target_path}', but failed to load it: {e}", False)

    mode_desc = f"with arguments {meta['arg_names']}" if meta["has_args"] else "core-only (no arguments)"
    return (
        f"Custom command '{cmd_name}' created ({mode_desc}) at {target_path}.\n"
        f"You can now run '{cmd_name}' directly or edit it with 'custom edit {cmd_name}'.",
        True,
    )


def cmd_custom(args, stdin, ctx):
    if not args:
        return (f"Argument error: Missing subcommand for 'custom'.\n{USAGE}", False)

    sub = args[0].lower()
    rest = args[1:]

    if sub == "template":
        if len(rest) > 1:
            return ("Argument error: 'custom template' accepts at most 1 command name.", False)
        name = rest[0] if rest else "mycmd"
        return (render_template(name), True)

    if sub in ("create", "new", "build"):
        return _cmd_create(rest, ctx)

    if sub == "list":
        if rest:
            return ("Argument error: 'custom list' does not accept arguments.", False)
        _, metas = load_all_custom_commands()
        if not metas:
            return ("No custom commands created yet. Create one with: custom create <name>", True)
        lines = ["Custom commands:"]
        for m in metas:
            mode = f"args: {', '.join(m['arg_names'])}" if m["has_args"] else "core-only (no args)"
            lines.append(f"  {m['name']}  [{mode}]  - {m['description']}")
        return ("\n".join(lines), True)

    if sub == "reload":
        if len(rest) > 1:
            return ("Argument error: 'custom reload' accepts at most 1 command name.", False)
        if rest:
            fpath = os.path.join(CUSTOM_CMDS_DIR, f"{rest[0]}.py")
            if not os.path.isfile(fpath):
                return (f"Error: Custom command '{rest[0]}' not found.", False)
            try:
                cmd_name, handler, _meta = load_single_custom_command(fpath)
                ctx["dispatch"][cmd_name] = handler
                return (f"Reloaded custom command '{cmd_name}'.", True)
            except Exception as e:
                return (f"Error reloading '{rest[0]}': {e}", False)
        handlers, _ = load_all_custom_commands()
        ctx["dispatch"].update(handlers)
        return (f"Reloaded {len(handlers)} custom command(s).", True)

    if sub == "edit":
        if len(rest) != 1:
            return ("Argument error: 'custom edit' expects 1 command name.\nUsage: custom edit <name>", False)
        fpath = os.path.join(CUSTOM_CMDS_DIR, f"{rest[0]}.py")
        if not os.path.isfile(fpath):
            return (f"Error: Custom command '{rest[0]}' not found. Create it first with 'custom create {rest[0]}'.", False)
        if "unive" in ctx["dispatch"]:
            ctx["dispatch"]["unive"]([fpath], "", ctx)
        else:
            return (f"Editor 'unive' is unavailable. File path: {fpath}", False)
        try:
            cmd_name, handler, _meta = load_single_custom_command(fpath)
            ctx["dispatch"][cmd_name] = handler
            return (f"Saved and reloaded custom command '{cmd_name}'.", True)
        except Exception as e:
            return (f"Error reloading '{rest[0]}' after edit: {e}", False)

    if sub in ("delete", "remove"):
        if len(rest) != 1:
            return ("Argument error: 'custom delete' expects 1 command name.\nUsage: custom delete <name>", False)
        name = rest[0]
        fpath = os.path.join(CUSTOM_CMDS_DIR, f"{name}.py")
        if not os.path.isfile(fpath):
            return (f"Error: Custom command '{name}' not found.", False)
        os.remove(fpath)
        if name in ctx["dispatch"] and name not in ctx.get("builtins", set()):
            del ctx["dispatch"][name]
        return (f"Custom command '{name}' deleted.", True)

    return (f"Argument error: Unknown subcommand '{sub}'.\n{USAGE}", False)


def register():
    cmds = {"custom": cmd_custom}
    loaded, _ = load_all_custom_commands()
    cmds.update(loaded)
    return cmds
