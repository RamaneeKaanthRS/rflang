# commands/access.py
# Radiant "access" and "allow" commands

import getpass

def cmd_access(args, stdin, ctx):
    """
    access <target> [-r | -a | -vcc]
    Example:
      access sample.txt
      access /storage -r
      access /storage -a
      access /storage -vcc
    """
    if not args:
        return ("Usage: access <target> [-r|-a|-vcc]", False)

    target = args[0]
    flags = args[1:] if len(args) > 1 else []

    mode = "normal"
    if "-r" in flags:
        mode = "restricted"
    elif "-a" in flags:
        # for realism we can simulate password prompt
        # but here just flag it
        mode = "unrestricted (password required)"
    elif "-vcc" in flags:
        mode = "virtual copy (sandbox)"

    return (f"Access granted to {target} with mode: {mode}", True)


def cmd_allow(args, stdin, ctx):
    """
    allow access <target> <username> [-r|-a|-vcc]
    Example:
      allow access /storage raman -a
    """
    if len(args) < 3 or args[0] != "access":
        return ("Usage: allow access <target> <username> [-r|-a|-vcc]", False)

    target, user = args[1], args[2]
    flags = args[3:] if len(args) > 3 else []

    mode = "normal"
    if "-r" in flags:
        mode = "restricted"
    elif "-a" in flags:
        mode = "unrestricted"
    elif "-vcc" in flags:
        mode = "virtual copy"
    else:
        print("Warning: No mode specified, defaulting to normal access.")
    current = getpass.getuser()
    return (f"User '{user}' allowed access to {target} in {mode} mode (granted by {current})", True)


def register():
    return {
        "access": cmd_access,
        "allow": cmd_allow
    }
