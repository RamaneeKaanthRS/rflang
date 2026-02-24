import os
import sys

def run(args, stdin, ctx):
    if not args:
        return ("Usage: run <file>\n\nThis command runs the specified file line by line in the Radiant interpreter.\nEach line is processed as a command, and execution stops on any error.\n\nSupported file types: Any text file with commands (one per line)", False)
    
    file_path = args[0]
    
    # Handle both absolute and relative paths
    if not os.path.isabs(file_path):
        # If relative path, try to resolve it relative to current working directory
        file_path = os.path.abspath(file_path)
    
    if not os.path.isfile(file_path):
        return (f"File not found: {file_path}\nTry using absolute path or check if file exists", False)
    
    try:
        # Read the file content
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        if not lines:
            return (f"File {file_path} is empty", False)
        
        output_lines = []
        output_lines.append(f"=== Running file: {file_path} ===")
        output_lines.append(f"Total lines to process: {len(lines)}")
        output_lines.append("")
        
        # Process each line
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            output_lines.append(f"[Line {line_num}] Executing: {line}")
            
            try:
                # Execute the command using the context dispatch
                if line in ctx["dispatch"]:
                    # Built-in command
                    result, success = ctx["dispatch"][line]([], "", ctx)
                    if success:
                        output_lines.append(f"  ✓ Success: {result}")
                    else:
                        output_lines.append(f"  ✗ Failed: {result}")
                else:
                    # Try to execute as a command with arguments
                    import shlex
                    tokens = shlex.split(line)
                    if tokens and tokens[0] in ctx["dispatch"]:
                        cmd_name = tokens[0]
                        cmd_args = tokens[1:]
                        result, success = ctx["dispatch"][cmd_name](cmd_args, "", ctx)
                        if success:
                            output_lines.append(f"  ✓ Success: {result}")
                        else:
                            output_lines.append(f"  ✗ Failed: {result}")
                    else:
                        # Command not found
                        error_msg = f"Command not found: {line}"
                        output_lines.append(f"  ✗ Error: {error_msg}")
                        output_lines.append("")
                        output_lines.append("=== EXECUTION TERMINATED ===")
                        output_lines.append(f"Error: {error_msg}")
                        output_lines.append(f"Line: {line_num}")
                        output_lines.append(f"Command: {line}")
                        output_lines.append("")
                        output_lines.append("Available commands:")
                        for cmd in sorted(ctx["dispatch"].keys()):
                            output_lines.append(f"  - {cmd}")
                        return ("\n".join(output_lines), False)
                        
            except Exception as e:
                # Handle any execution errors
                error_msg = f"Execution error: {str(e)}"
                output_lines.append(f"  ✗ Error: {error_msg}")
                output_lines.append("")
                output_lines.append("=== EXECUTION TERMINATED ===")
                output_lines.append(f"Error: {error_msg}")
                output_lines.append(f"Line: {line_num}")
                output_lines.append(f"Command: {line}")
                output_lines.append(f"Error Type: {type(e).__name__}")
                output_lines.append("")
                output_lines.append("Available commands:")
                for cmd in sorted(ctx["dispatch"].keys()):
                    output_lines.append(f"  - {cmd}")
                return ("\n".join(output_lines), False)
        
        # If we get here, all lines processed successfully
        output_lines.append("")
        output_lines.append("=== EXECUTION COMPLETED SUCCESSFULLY ===")
        output_lines.append(f"All {len(lines)} lines processed without errors")
        
        return ("\n".join(output_lines), True)
        
    except PermissionError:
        return (f"Permission denied: Cannot read {file_path}", False)
    except UnicodeDecodeError:
        return (f"Error: File {file_path} contains invalid characters or encoding", False)
    except Exception as e:
        return (f"Error reading file: {e}", False)

def register():
    return {"run": run}
