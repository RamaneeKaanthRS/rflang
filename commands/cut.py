# cut.py - cut to clipboard or move directly to destination
from commands.fs_basic import cmd_cut_fs


def run(args, stdin, ctx):
    return cmd_cut_fs(args, stdin, ctx)


def register():
    return {"cut": run}
