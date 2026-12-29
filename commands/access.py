# commands/access.py
# Radiant "access" and "allow" commands

import getpass

VALID_FLAGS = {"-r": "restricted", "-a": "unrestricted (password required)", "-vcc": "virtual copy (sandbox)"}
DEFAULT_MODES = {
    "normal": "normal",
    "restricted": "restricted",
    "unrestricted": "unrestricted (password required)",
    "vcc": "virtual copy (sandbox)",
}


def cmd_access(args, stdin, ctx):
    """
    access <target> [-r | -a | -vcc]
    """
    if not args:
        return ("Argument error: Missing <target>.\nUsage: access <target> [-r | -a | -vcc]", False)

    target = args[0]
    if target.startswith("-"):
        return (f"Argument error: Expected <target> first, got option '{target}'.\nUsage: access <target> [-r | -a | -vcc]", False)

    flags = args[1:]
    if len(flags) > 1:
        return ("Argument error: Specify at most one mode flag (-r, -a, or -vcc).", False)

    default_key = ctx.get("settings", {}).get("default_access_mode", "normal")
    mode = DEFAULT_MODES.get(default_key, "normal")
    if flags:
        if flags[0] not in VALID_FLAGS:
            return (f"Argument error: Unknown flag '{flags[0]}'. Valid flags: -r, -a, -vcc", False)
        mode = VALID_FLAGS[flags[0]]

    target_desc = "all targets (*)" if target == "*" else target
    return (f"Access granted to {target_desc} with mode: {mode}", True)


def cmd_allow(args, stdin, ctx):
    """
    allow access <target> <username> [-r | -a | -vcc]
    """
    if len(args) < 3 or args[0] != "access":
        return ("Argument error: Invalid syntax.\nUsage: allow access <target> <username> [-r | -a | -vcc]", False)

    target, user = args[1], args[2]
    flags = args[3:]
    if len(flags) > 1:
        return ("Argument error: Specify at most one mode flag (-r, -a, or -vcc).", False)

    default_key = ctx.get("settings", {}).get("default_access_mode", "normal")
    mode = DEFAULT_MODES.get(default_key, "normal")
    if flags:
        if flags[0] not in VALID_FLAGS:
            return (f"Argument error: Unknown flag '{flags[0]}'. Valid flags: -r, -a, -vcc", False)
        mode = VALID_FLAGS[flags[0]]

    current = ctx.get("settings", {}).get("user", getpass.getuser())
    target_desc = "all targets (*)" if target == "*" else target
    return (f"User '{user}' allowed access to {target_desc} in {mode} mode (granted by {current})", True)


def register():
    return {
        "access": cmd_access,
        "allow": cmd_allow,
    }
