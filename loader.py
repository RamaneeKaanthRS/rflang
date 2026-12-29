
import os, importlib.util, sys

def load_commands_from_dir(directory):
    registry = {}
    if not os.path.isdir(directory):
        return registry
    for fname in os.listdir(directory):
        if not fname.endswith(".py"): 
            continue
        if fname.startswith("_"): 
            continue
        path = os.path.join(directory, fname)
        mod_name = f"dyn_{os.path.basename(directory)}_{fname[:-3]}"
        spec = importlib.util.spec_from_file_location(mod_name, path)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
                if hasattr(mod, "register"):
                    registry.update(mod.register())
            except Exception as e:
                print(f"[loader] Failed to load {fname}: {e}")
    return registry
