def cmd_help(args, stdin, ctx):
    """
    Show available commands (no operators).
    """
    cmds = []
    for name in ctx["dispatch"].keys():   # <--- use ctx["dispatch"]
        if name in ["add","sub","mul","div","mod","pow","and","or","not",
                    "+","-","*","/","%","^","&","!"]:
            continue
        cmds.append(name)

    cmds = sorted(set(cmds))
    return ("Available commands:\n" + "\n".join(cmds), True)

def register():
    return {"help": cmd_help}
