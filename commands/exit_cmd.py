
def run(args, stdin, ctx):
    raise SystemExit

def register():
    return {"exit": run}
