
def run(args, stdin, ctx):
    text = " ".join(args)
    if stdin:
        text = (text + ("\n" if text else "")) + stdin
    return (text, True)

def register():
    return {"echo": run}
