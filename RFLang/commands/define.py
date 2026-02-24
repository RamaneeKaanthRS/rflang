# extras/define_cmd.py

DEFINED = {"vars": {}, "envs": {}, "vcc": {}}

def run(args, stdin, ctx):
    if not args or len(args) < 2:
        return ("Usage: define <parameter> <name>", False)

    param, name = args[0], args[1]

    if param == "-v":
        if "=" not in name:
            return ("Error: Use format define -v key=value", False)
        key, val = name.split("=", 1)
        DEFINED["vars"][key] = val
        return (f"Variable '{key}' set to '{val}'", True)

    if param == "-env":
        DEFINED["envs"][name] = {}
        return (f"Virtual environment '{name}' created", True)

    if param == "-vcc":
        DEFINED["vcc"][name] = {"fs": {}}
        return (f"Virtual PC '{name}' created", True)

    return ("Unknown parameter. Use -v, -env, or -vcc", False)

def register():
    return {"define": run}
