COMMAND_HELP = {
    "move": (
        "move - Change current working directory or enter a VCC\n"
        "Usage: move <path>\n"
        "Arguments:\n"
        "  <path>   Required. Target folder, VCC name, '/', '..', '.', '~' (home_path), or wildcard (if unique).\n"
        "Examples:\n"
        "  move projects\n"
        "  move ~\n"
        "  move .."
    ),
    "mkd": (
        "mkd - Create a new folder in the current directory\n"
        "Usage: mkd <foldername>\n"
        "Arguments:\n"
        "  <foldername>   Required. Name of the new folder (no slashes or '.'/'..').\n"
        "Examples:\n"
        "  mkd docs"
    ),
    "rmd": (
        "rmd - Remove a folder or VCC recursively\n"
        "Usage: rmd <name|pattern>\n"
        "Arguments:\n"
        "  <name|pattern>   Required. Folder or VCC name, or wildcard pattern ('*', '?').\n"
        "Examples:\n"
        "  rmd oldfiles\n"
        "  rmd temp_*"
    ),
    "copy": (
        "copy - Copy virtual file(s) or folder(s) to clipboard or directly to a destination\n"
        "Usage:\n"
        "  copy <item|pattern>\n"
        "  copy <source|pattern> <destination>\n"
        "  copy -s <file> > <destination>\n"
        "  copy -all > <destination>\n"
        "Arguments:\n"
        "  <item|pattern>   Item name or wildcard ('*', '?') to copy into the clipboard for 'paste'.\n"
        "  -s <file>        Copy a single file's contents to <destination>.\n"
        "  -all             Copy a listing of all files in current directory to <destination>.\n"
        "  > <destination>  Target file or folder path.\n"
        "Examples:\n"
        "  copy notes.txt\n"
        "  copy *.rfe\n"
        "  copy -s notes.txt > backup.txt"
    ),
    "cut": (
        "cut - Cut item(s) to clipboard for 'paste' or move them directly to a destination\n"
        "Usage:\n"
        "  cut <item|pattern>\n"
        "  cut <source|pattern> <destination>\n"
        "  cut -s <file> > <destination>\n"
        "Arguments:\n"
        "  <item|pattern>   Item name or wildcard ('*', '?') to mark for moving via 'paste'.\n"
        "  -s <file>        Move a single file to <destination>.\n"
        "  <destination>    Target file or folder/VCC path.\n"
        "Examples:\n"
        "  cut report.txt\n"
        "  cut *.txt archive"
    ),
    "paste": (
        "paste - Paste items previously copied or cut with 'copy'/'cut'\n"
        "Usage: paste [destination_or_new_name]\n"
        "Arguments:\n"
        "  [destination_or_new_name]   Optional. Target folder/VCC path, or new name when pasting 1 item.\n"
        "Examples:\n"
        "  paste\n"
        "  paste backup_name.txt"
    ),
    "undo": (
        "undo - Revert recent virtual filesystem, variable, or setting changes\n"
        "Usage: undo [steps]\n"
        "Arguments:\n"
        "  [steps]   Optional positive integer (default: 1). Bounded by 'version_history' (default: 5).\n"
        "Examples:\n"
        "  undo\n"
        "  undo 2"
    ),
    "redo": (
        "redo - Re-apply previously undone changes\n"
        "Usage: redo [steps]\n"
        "Arguments:\n"
        "  [steps]   Optional positive integer (default: 1).\n"
        "Examples:\n"
        "  redo"
    ),
    "history": (
        "history - Display recorded version history (undo/redo steps)\n"
        "Usage: history\n"
        "Arguments:\n"
        "  None. Configure capacity via: set version_history <n>"
    ),
    "del": (
        "del - Delete file(s) from the current directory\n"
        "Usage: del <filename|pattern>\n"
        "Arguments:\n"
        "  <filename|pattern>   Required. File name or wildcard ('*' deletes all files, '*.txt', etc.).\n"
        "Examples:\n"
        "  del test.txt\n"
        "  del *"
    ),
    "rename": (
        "rename - Rename a file, folder, or VCC in the current directory\n"
        "Usage: rename <old_name> <new_name>\n"
        "Arguments:\n"
        "  <old_name>   Required. Existing item name in current directory.\n"
        "  <new_name>   Required. New unique name (no slashes).\n"
        "Examples:\n"
        "  rename draft.txt final.txt"
    ),
    "list": (
        "list - Display directory contents, VCCs, packages, variables, drives, or network\n"
        "Usage: list <dir [pattern]|vcc|packages|vars|drives|network>\n"
        "Arguments:\n"
        "  dir [pattern]   List current directory (shows [Inside VCC: ...] if inside a VCC); optional wildcard filter.\n"
        "  vcc             List all Virtual Computer Copies in RFLang.\n"
        "  packages        List installed packages.\n"
        "  vars            List all user variables and stored functions.\n"
        "  drives          List virtual drives.\n"
        "  network         List active network sockets.\n"
        "Examples:\n"
        "  list dir\n"
        "  list dir *.rfe\n"
        "  list vcc"
    ),
    "define": (
        "define - Create variables, stored functions, environments, or Virtual Computer Copies (VCC)\n"
        "Usage:\n"
        "  define -v <key>=<value>\n"
        "  define -fn <name>[(params)] = <command_body>\n"
        "  define -env <name>\n"
        "  define -vcc <name>\n"
        "Arguments:\n"
        "  -v <key>=<value>       Define a variable (supports numbers, IPs, operators, math expressions).\n"
        "  -fn <name>=<body>      Store a reusable command/function in a variable.\n"
        "  -env <name>            Create a named virtual environment.\n"
        "  -vcc <name>            Create a VCC in the current directory.\n"
        "Examples:\n"
        "  define -v main=10.0.0.1\n"
        "  define -vcc lab_pc"
    ),
    "set": (
        "set - View or modify system settings and variables\n"
        "Usage:\n"
        "  set\n"
        "  set -options\n"
        "  set <option_or_var> <value>\n"
        "  set <option_or_var>=<value>\n"
        "  set -reset [option]\n"
        "Arguments:\n"
        "  (no args)     Show all system settings, user variables, and stored functions.\n"
        "  -options      Show every system option with defaults and descriptions.\n"
        "  -reset [key]  Reset one system option or all options to defaults.\n"
        "  <key> <val>   Update a system option (e.g. version_history, home_path, prompt) or user variable.\n"
        "Examples:\n"
        "  set version_history 10\n"
        "  set home_path /projects\n"
        "  set -options"
    ),
    "unset": (
        "unset - Remove a variable/function or reset a system setting\n"
        "Usage: unset <name>\n"
        "Arguments:\n"
        "  <name>   Required. Variable, stored function, or system setting name."
    ),
    "import": (
        "import - Import files or folders from your real PC into a virtual folder or VCC\n"
        "Usage: import <host_path|pattern> [-folder [dest] | -vcc [vcc_name]]\n"
        "Arguments:\n"
        "  <host_path|pattern>   Required. Path or wildcard pattern ('*.txt') on your real PC.\n"
        "  -folder [dest]        Optional. Import to a folder (arrow-key menu if [dest] is omitted).\n"
        "  -vcc [vcc_name]       Optional. Import to a VCC (lists all VCCs with arrow keys if omitted).\n"
        "Examples:\n"
        "  import ./notes.txt\n"
        "  import ./scripts/*.rfe -vcc"
    ),
    "custom": (
        "custom - Build custom RFLang commands from a structured template\n"
        "Usage:\n"
        "  custom template [name]\n"
        "  custom create <name> [-core | -args <a,b,...>]\n"
        "  custom list | edit <name> | reload [name] | delete <name>\n"
        "Arguments:\n"
        "  template [name]    Display the starter template (ARGUMENTS + core function).\n"
        "  create <name>      Create a new command; uses interactive wizard if flags omitted.\n"
        "    -core            Build a core-only command with empty ARGUMENTS (takes no args).\n"
        "    -args <a,b,...>  Pre-populate ARGUMENTS so the command accepts those arguments.\n"
        "  edit <name>        Open the command in the editor and reload it.\n"
        "  reload [name]      Reload custom command(s) into the active terminal.\n"
        "  delete <name>      Remove a custom command.\n"
        "Examples:\n"
        "  custom create pingme -core\n"
        "  custom create greet -args target,--loud"
    ),
    "load": (
        "load - Load and execute a .rfe script file\n"
        "Usage: load <file.rfe>\n"
        "Arguments:\n"
        "  <file.rfe>   Required. Path to a .rfe script (on real PC or in virtual directory).\n"
        "Examples:\n"
        "  load hi.rfe"
    ),
    "run": (
        "run - Run a .rfe script line by line with line status reporting\n"
        "Usage: run <file.rfe>\n"
        "Arguments:\n"
        "  <file.rfe>   Required. Path to a .rfe script (on real PC or in virtual directory).\n"
        "Examples:\n"
        "  run setup.rfe"
    ),
    "install": (
        "install - Install a Python package (.py) or script (.rfe)\n"
        "Usage: install <file.py | file.rfe | -list>\n"
        "Arguments:\n"
        "  <file>   Required. .py packages are installed into pkg/ and registered; .rfe files into extendable_packages/.\n"
        "           Also resolves package names directly from extendable_packages/.\n"
        "  -list    List available packages in extendable_packages/.\n"
        "Examples:\n"
        "  install extendable_packages/vscode_nano.py\n"
        "  install -list"
    ),
    "uninstall": (
        "uninstall - Remove an installed package\n"
        "Usage: uninstall <package>\n"
        "Arguments:\n"
        "  <package>   Required. Name of an installed package (built-in commands cannot be uninstalled)."
    ),
    "access": (
        "access - Access a target with an optional security mode\n"
        "Usage: access <target> [-r | -a | -vcc]\n"
        "Arguments:\n"
        "  <target>   Required. Path, resource, or '*' for all targets.\n"
        "  -r         Restricted mode.\n"
        "  -a         Unrestricted mode.\n"
        "  -vcc       Virtual copy (sandbox) mode."
    ),
    "allow": (
        "allow - Grant a user access to a target\n"
        "Usage: allow access <target> <username> [-r | -a | -vcc]\n"
        "Arguments:\n"
        "  access       Required literal keyword.\n"
        "  <target>     Required. Resource path or '*'.\n"
        "  <username>   Required. Username to grant access to.\n"
        "  -r|-a|-vcc   Optional access mode flag."
    ),
    "echo": (
        "echo - Display text or variable values\n"
        "Usage: echo <text...>\n"
        "Arguments:\n"
        "  <text...>   Text or variable names (unquoted var names, %var%, or $var expand automatically).\n"
        "Examples:\n"
        "  echo main\n"
        "  echo \"literal main\" > out.txt"
    ),
    "calc": (
        "calc - Evaluate arithmetic, IPv4/IPv6, operator, and conditional expressions\n"
        "Usage: calc <expression>\n"
        "Arguments:\n"
        "  <expression>   Infix or prefix expression supporting +, -, *, /, %, ^, ==, !=, <, <=, >, >=, like, and, or, not.\n"
        "Examples:\n"
        "  calc 10 + 5 * 2\n"
        "  calc main + 1\n"
        "  calc add 2 (mul 3 4)"
    ),
    "test": (
        "test - Evaluate a conditional expression (returns True/False)\n"
        "Usage: test <condition>\n"
        "Arguments:\n"
        "  <condition>   Supports ==, !=, <, <=, >, >=, like (with '*'), in, and, or, not.\n"
        "Examples:\n"
        "  test x > 5\n"
        "  test hi.rfe like *.rfe"
    ),
    "if": (
        "if - Conditionally execute a command\n"
        "Usage: if <condition> then <command> [else <command>]\n"
        "Arguments:\n"
        "  <condition>   Boolean/comparison/wildcard condition.\n"
        "  then <cmd>    Required. Command executed when condition is true.\n"
        "  else <cmd>    Optional. Command executed when condition is false.\n"
        "Examples:\n"
        "  if main == 10.0.0.1 then request main -n 1 else echo Other IP"
    ),
    "call": (
        "call - Invoke a stored function variable\n"
        "Usage: call <func_name> [args...]\n"
        "Arguments:\n"
        "  <func_name>   Required. Name of a function stored via 'f = func(...): ...' or 'define -fn'.\n"
        "  [args...]     Optional arguments bound to function parameters."
    ),
    "systeminfo": (
        "systeminfo - Show host OS, Python version, active user, and terminal info\n"
        "Usage: systeminfo\n"
        "Arguments:\n"
        "  None."
    ),
    "ipcfg": (
        "ipcfg - Display IP configuration\n"
        "Usage: ipcfg [-all]\n"
        "Arguments:\n"
        "  -all   Optional. Show detailed host, OS, MAC, DHCP, and DNS information."
    ),
    "request": (
        "request - Test/resolve connectivity to a host (ping)\n"
        "Usage: request <host> [-n <count>]\n"
        "Arguments:\n"
        "  <host>       Required. Hostname, IP address, or variable holding an IP (e.g. main).\n"
        "  -n <count>   Optional positive integer packet count (default from 'set default_ping_count').\n"
        "Examples:\n"
        "  request main -n 2"
    ),
    "tracert": (
        "tracert - Trace route to a host\n"
        "Usage: tracert <host>\n"
        "Arguments:\n"
        "  <host>   Required. Hostname, IP address, or variable holding an IP."
    ),
    "dnsqerry": (
        "dnsqerry - Resolve a hostname via DNS\n"
        "Usage: dnsqerry <hostname>\n"
        "Arguments:\n"
        "  <hostname>   Required. Domain/hostname to resolve."
    ),
    "unive": (
        "unive - Open the universal terminal text editor\n"
        "Usage: unive <filename>\n"
        "Arguments:\n"
        "  <filename>   Required. File path to view or edit."
    ),
    "clear": (
        "clear - Clear the terminal screen\n"
        "Usage: clear\n"
        "Arguments:\n"
        "  None."
    ),
    "help": (
        "help - List available commands or show detailed usage and argument help\n"
        "Usage: help [command]\n"
        "Arguments:\n"
        "  [command]   Optional. Show detailed explanation, arguments, and examples for <command>."
    ),
    "exit": (
        "exit - Exit the RFLang terminal\n"
        "Usage: exit\n"
        "Arguments:\n"
        "  None."
    ),
}

MATH_OPS = {"add", "sub", "mul", "div", "mod", "pow", "and", "or", "not", "+", "-", "*", "/", "%", "^", "&", "!"}


def cmd_help(args, stdin, ctx):
    if len(args) > 1:
        return ("Argument error: 'help' accepts at most 1 command name.\nUsage: help [command]", False)

    if len(args) == 1:
        target = args[0]
        if target in COMMAND_HELP:
            return (COMMAND_HELP[target], True)
        if target in ctx["dispatch"]:
            fn = ctx["dispatch"][target]
            doc = (fn.__doc__ or "").strip()
            if doc:
                return (f"{target}\n  {doc}", True)
            return (f"{target}: Registered command (no extended help available).", True)
        if target in ctx.get("functions", {}):
            fn = ctx["functions"][target]
            params = ", ".join(fn["params"])
            return (f"{target}({params}) - Stored user function\nBody: {fn['body']}", True)
        return (f"Error: Unknown command '{target}'. Type 'help' to see available commands.", False)

    cmds = sorted(name for name in ctx["dispatch"].keys() if name not in MATH_OPS)
    return (
        "Available commands (type 'help <command>' for detailed argument explanations):\n  " + "\n  ".join(cmds),
        True,
    )


def register():
    return {"help": cmd_help}
