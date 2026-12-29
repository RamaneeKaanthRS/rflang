"""Custom RFLang command: track"""

COMMAND_NAME = 'track'
DESCRIPTION = "Custom command 'track'"

# --- FUNCTION ARGUMENTS ---
# If anything is defined under ARGUMENTS, the command accepts & validates those arguments.
# If ARGUMENTS is empty, the created command takes no arguments and depends only on core().
ARGUMENTS = {
    # Define arguments here (e.g. 'target': {'required': True, 'help': 'Target name'}).
    # Leave empty ({}) so the command takes NO arguments and depends only on core().
}


# --- CORE FUNCTION ---
def core():
    return ("[track] executed (core only)", True)
