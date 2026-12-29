# Installer for adding 'load' command to Radiant CMD

import os


def install(commands):
    """
    Registers the 'load' command into Radiant's CMD.
    'commands' is the shared command dictionary from main program.
    """

    def load_command(args):
        if len(args) != 1:
            return "Usage: load <filename.rfe>"

        filename = args[0]

        if not os.path.isfile(filename):
            return f"Error: File '{filename}' not found."

        if not filename.lower().endswith(".rfe"):
            return "Error: Unsupported file extension. Only .rfe files are supported."

        try:
            with open(filename, "r", encoding="utf-8") as f:
                content = f.read()

            output = f"[Radiant CMD] Running {filename}...\n"
            output += "-" * 40 + "\n"
            output += content.strip() + "\n"
            output += "-" * 40 + "\n"
            output += "[Execution Completed]"
            return output

        except Exception as e:
            return f"Error while loading file: {str(e)}"

    commands["load"] = load_command
    return "Command 'load' installed successfully!"
