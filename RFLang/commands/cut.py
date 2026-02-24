# cut.py - works like copy with extended options
from commands.fs_basic import cmd_copy

def run(args, stdin, ctx):
    # Just call the copy logic
    return cmd_copy(args, stdin, ctx)

def register():
    return {"cut": run}