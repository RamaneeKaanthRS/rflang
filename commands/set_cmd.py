# commands/set_cmd.py
# System configuration & variable management for RFLang.

import getpass

from db import delete_setting, save_setting

SETTING_SPECS = {
    "version_history": {
        "default": "5",
        "type": "nonneg_int",
        "aliases": ["history_limit", "undo_steps", "max_history"],
        "desc": "Maximum number of undo/redo version history steps to keep (default: 5).",
    },
    "home_path": {
        "default": "/",
        "type": "path",
        "aliases": ["home", "default_path"],
        "desc": "Default starting directory path and target for 'move ~'.",
    },
    "prompt": {
        "default": "RF:{path}> ",
        "type": "str",
        "aliases": ["prompt_format"],
        "desc": "Terminal prompt template (supports {path}, {vcc}, {user}, {time}, {status}).",
    },
    "echo": {
        "default": "on",
        "type": "bool",
        "aliases": ["echo_mode"],
        "desc": "Show command output and script line execution ('on' or 'off').",
    },
    "verbose": {
        "default": "off",
        "type": "bool",
        "aliases": [],
        "desc": "Show detailed diagnostic info such as variable expansions ('on' or 'off').",
    },
    "color": {
        "default": "on",
        "type": "bool",
        "aliases": ["ansi", "colors"],
        "desc": "Enable or disable ANSI terminal colors ('on' or 'off').",
    },
    "confirm_delete": {
        "default": "off",
        "type": "bool",
        "aliases": ["safe_delete"],
        "desc": "Require confirmation before wildcard deletions like 'del *' ('on' or 'off').",
    },
    "auto_save_history": {
        "default": "on",
        "type": "bool",
        "aliases": ["track_versions"],
        "desc": "Automatically record version snapshots for undo/redo ('on' or 'off').",
    },
    "default_ping_count": {
        "default": "4",
        "type": "pos_int",
        "aliases": ["ping_count"],
        "desc": "Default packet count (-n) used by the 'request' command.",
    },
    "default_tracert_hops": {
        "default": "5",
        "type": "pos_int",
        "aliases": ["tracert_hops"],
        "desc": "Default maximum hop count used by the 'tracert' command.",
    },
    "default_access_mode": {
        "default": "normal",
        "type": "choice",
        "choices": ["normal", "restricted", "unrestricted", "vcc"],
        "aliases": ["access_mode"],
        "desc": "Default mode for 'access' and 'allow' when no flag is supplied.",
    },
    "default_ext": {
        "default": ".rfe",
        "type": "choice",
        "choices": [".rfe"],
        "aliases": ["script_ext"],
        "desc": "Default script file extension for RFLang (.rfe).",
    },
    "editor": {
        "default": "unive",
        "type": "str",
        "aliases": ["default_editor"],
        "desc": "Default text editor command used by 'custom edit'.",
    },
    "pkg_path": {
        "default": "pkg",
        "type": "str",
        "aliases": ["path"],
        "desc": "Relative directory used for installed packages.",
    },
    "user": {
        "default": getpass.getuser(),
        "type": "str",
        "aliases": ["username"],
        "desc": "Active terminal username displayed in prompt and access grants.",
    },
    "overwrite": {
        "default": "on",
        "type": "bool",
        "aliases": ["clobber"],
        "desc": "Allow '>' redirection and 'paste' to overwrite existing files ('on' or 'off').",
    },
    "wildcard": {
        "default": "on",
        "type": "bool",
        "aliases": ["glob"],
        "desc": "Enable wildcard matching ('*', '?') in commands ('on' or 'off').",
    },
    "case_sensitive": {
        "default": "on",
        "type": "bool",
        "aliases": [],
        "desc": "Case-sensitive path and wildcard matching ('on' or 'off').",
    },
    "error_detail": {
        "default": "off",
        "type": "bool",
        "aliases": ["debug"],
        "desc": "Include extra error context when commands fail ('on' or 'off').",
    },
    "max_recursion": {
        "default": "20",
        "type": "pos_int",
        "aliases": ["max_depth"],
        "desc": "Maximum call depth for stored function variables.",
    },
}

DEFAULT_SETTINGS = {k: v["default"] for k, v in SETTING_SPECS.items()}

ALIAS_TO_CANONICAL = {}
for _k, _spec in SETTING_SPECS.items():
    ALIAS_TO_CANONICAL[_k.lower()] = _k
    for _al in _spec["aliases"]:
        ALIAS_TO_CANONICAL[_al.lower()] = _k


def resolve_setting_key(name):
    return ALIAS_TO_CANONICAL.get(name.lower())


def validate_setting_value(canonical_key, raw_value):
    spec = SETTING_SPECS[canonical_key]
    stype = spec["type"]
    val = str(raw_value).strip()

    if stype == "bool":
        low = val.lower()
        if low in ("on", "true", "1", "yes"):
            return "on", None
        if low in ("off", "false", "0", "no"):
            return "off", None
        return None, f"Argument error: '{canonical_key}' must be 'on' or 'off' (got '{raw_value}')."

    if stype == "nonneg_int":
        try:
            n = int(val)
            if n < 0:
                raise ValueError
            return str(n), None
        except ValueError:
            return None, f"Argument error: '{canonical_key}' must be an integer >= 0 (got '{raw_value}')."

    if stype == "pos_int":
        try:
            n = int(val)
            if n <= 0:
                raise ValueError
            return str(n), None
        except ValueError:
            return None, f"Argument error: '{canonical_key}' must be a positive integer (got '{raw_value}')."

    if stype == "choice":
        low = val.lower()
        choices = spec["choices"]
        if low not in choices:
            return None, f"Argument error: '{canonical_key}' must be one of: {', '.join(choices)}."
        return low, None

    if stype == "path":
        if not val:
            return None, f"Argument error: '{canonical_key}' cannot be empty."
        if not val.startswith("/"):
            val = "/" + val
        return val, None

    # 'str'
    return val, None


def _format_options_table():
    lines = ["System Settings Options (use: set <option> <value> | set -reset [option]):"]
    for key, spec in SETTING_SPECS.items():
        aliases = f" (aliases: {', '.join(spec['aliases'])})" if spec["aliases"] else ""
        lines.append(f"  {key:<22} default={spec['default']!r:<12} - {spec['desc']}{aliases}")
    return "\n".join(lines)


def cmd_set(args, stdin, ctx):
    settings = ctx["settings"]
    conn = ctx["conn"]
    vars_dict = ctx["vars"]

    if not args:
        lines = ["System Settings:"]
        for key in sorted(SETTING_SPECS.keys()):
            lines.append(f"  {key} = {settings.get(key, DEFAULT_SETTINGS[key])}")
        if vars_dict:
            lines.append("\nUser Variables:")
            for k in sorted(vars_dict.keys()):
                lines.append(f"  {k} = {vars_dict[k]}")
        if ctx.get("functions"):
            lines.append("\nStored Functions:")
            for k, fn_info in sorted(ctx["functions"].items()):
                params = ", ".join(fn_info["params"])
                lines.append(f"  {k}({params}) -> {fn_info['body']}")
        return ("\n".join(lines), True)

    sub = args[0].lower()
    if sub in ("-options", "-list", "--options", "--list"):
        if len(args) > 1:
            return ("Argument error: 'set -options' does not take extra arguments.", False)
        return (_format_options_table(), True)

    if sub in ("-reset", "--reset", "default"):
        if len(args) == 1:
            for k, dval in DEFAULT_SETTINGS.items():
                settings[k] = dval
                delete_setting(conn, k)
            return ("All system settings reset to default values.", True)
        if len(args) == 2:
            ckey = resolve_setting_key(args[1])
            if not ckey:
                return (f"Argument error: Unknown system setting '{args[1]}'. Run 'set -options' to see valid options.", False)
            settings[ckey] = DEFAULT_SETTINGS[ckey]
            delete_setting(conn, ckey)
            return (f"System setting '{ckey}' reset to default '{DEFAULT_SETTINGS[ckey]}'.", True)
        return ("Argument error: 'set -reset' accepts at most 1 option name.", False)

    # Support `set key=value` or `set key value...`
    if "=" in args[0]:
        key_part, val_first = args[0].split("=", 1)
        raw_key = key_part.strip()
        raw_val = " ".join([val_first] + args[1:]).strip()
    elif len(args) >= 2 and args[1] == "=":
        raw_key = args[0].strip()
        raw_val = " ".join(args[2:]).strip()
    elif len(args) >= 2:
        raw_key = args[0].strip()
        raw_val = " ".join(args[1:]).strip()
    else:
        # Single key query: `set <key>`
        raw_key = args[0].strip()
        ckey = resolve_setting_key(raw_key)
        if ckey:
            return (f"{ckey} = {settings.get(ckey, DEFAULT_SETTINGS[ckey])}", True)
        if raw_key in vars_dict:
            return (f"{raw_key} = {vars_dict[raw_key]}", True)
        return (f"Error: Setting or variable '{raw_key}' is not defined. Use 'set -options' to view system options.", False)

    if not raw_key:
        return ("Argument error: Setting or variable name cannot be empty.", False)

    ckey = resolve_setting_key(raw_key)
    if ckey:
        validated, err = validate_setting_value(ckey, raw_val)
        if err:
            return (err, False)
        settings[ckey] = validated
        save_setting(conn, ckey, validated)
        # Apply side effects immediately
        if ckey == "version_history":
            limit = int(validated)
            if "undo_stack" in ctx and len(ctx["undo_stack"]) > limit:
                ctx["undo_stack"] = ctx["undo_stack"][-limit:] if limit > 0 else []
            if "redo_stack" in ctx and len(ctx["redo_stack"]) > limit:
                ctx["redo_stack"] = ctx["redo_stack"][-limit:] if limit > 0 else []
        return (f"System setting '{ckey}' set to '{validated}'.", True)

    # Otherwise store as user variable
    vars_dict[raw_key] = raw_val
    return (f"Variable '{raw_key}' set to '{raw_val}'.", True)


def cmd_unset(args, stdin, ctx):
    if len(args) != 1:
        return ("Argument error: 'unset' expects exactly 1 variable or setting name.\nUsage: unset <name>", False)
    name = args[0]
    if name in ctx.get("vars", {}):
        del ctx["vars"][name]
        return (f"Variable '{name}' removed.", True)
    if name in ctx.get("functions", {}):
        del ctx["functions"][name]
        return (f"Function '{name}' removed.", True)
    ckey = resolve_setting_key(name)
    if ckey:
        ctx["settings"][ckey] = DEFAULT_SETTINGS[ckey]
        delete_setting(ctx["conn"], ckey)
        return (f"System setting '{ckey}' reset to default '{DEFAULT_SETTINGS[ckey]}'.", True)
    return (f"Error: Variable or function '{name}' is not defined.", False)


def register():
    return {
        "set": cmd_set,
        "unset": cmd_unset,
    }
