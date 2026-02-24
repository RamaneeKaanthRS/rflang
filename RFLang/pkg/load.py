# install_load.py
# Installer for adding 'load' command to Radiant CMD

def install(commands):
    """
    Registers the 'load' command into Radiant's CMD.
    'commands' is the shared command dictionary from main program.
    """

    import os

    def load_command(args):
        if not args:
            return "Usage: load <filename>"

        filename = args[0]

        # Check if file exists
        if not os.path.isfile(filename):
            return f"Error: File '{filename}' not found."

        # Check extension
        if not (filename.endswith(".kgdr") or filename.endswith(".rfe")):
            return "Error: Unsupported file extension. Use .kgdr or .rfe"

        try:
            with open(filename, "r") as f:
                content = f.read()

            # Simulated execution inside Radiant
            output = f"[Radiant CMD] Running {filename}...\n"
            output += "-" * 40 + "\n"
            output += content.strip() + "\n"
            output += "-" * 40 + "\n"
            output += "[Execution Completed]"
            return output

        except Exception as e:
            return f"Error while loading file: {str(e)}"

    # Register command
    commands["load"] = load_command
    return "Command 'load' installed successfully!"
