# User Manual – Radiant Terminal

## 1. Introduction
**Radiant Terminal** is a learning-focused command-line environment that simulates many core system and network commands.  
It allows users to practice file management, networking commands, and package installation within a safe, controlled environment.  

Radiant includes:
- Virtual file system stored in a database  
- Built-in commands for managing files, directories, and networks  
- A package system to install new modules (extending functionality)  
- Operator support (`|`, `>`, `&&`, etc.)  

---

## 2. Starting Radiant
1. Unzip the **Radiant** folder.  
2. Open a terminal/command prompt.  
3. Navigate to the Radiant folder:  
   ```
   cd Radiant
   ```
4. Start the terminal:  
   ```
   python3 main.py
   ```
5. You will see:  
   ```
   Radiant Terminal. Type 'help' to list commands. Ctrl+C to quit.
   ```

---

## 3. Core Commands

### File & Directory Management
| Command   | Description | Example |
|-----------|-------------|---------|
| `move <path>` | Change current working directory | `move projects` |
| `mkd <name>` | Create a new directory | `mkd docs` |
| `rmd <name>` | Remove a directory (recursive) | `rmd oldfiles` |
| `copy [-all | -s <file>] > <dest>` | Copy files | `copy -s notes.txt > backup.txt` |
| `del <filename>` | Delete a file | `del test.txt` |
| `rename <old> <new>` | Rename file/folder | `rename draft.txt final.txt` |

### File Editing (via installable module `textedit.py`)
After installing:
```
install extendable_packages/vscode_nano.py
```
You can use:
| Command | Description | Example |
|----------|-------------|---------|
| `textedit read <file>` | Show contents | `textedit read notes.txt` |
| `textedit write <file> "text"` | Overwrite file | `textedit write notes.txt "Hello World"` |
| `textedit append <file> "text"` | Append text | `textedit append notes.txt "Second line"` |

### System & Network Commands
| Command | Description | Example |
|---------|-------------|---------|
| `systeminfo` | Show system information | `systeminfo` |
| `ipcfg [-all]` | Show IP config | `ipcfg -all` |
| `request <host> [-n count]` | Test network connectivity (ping) | `request 8.8.8.8 -n 2` |
| `tracert <host>` | Trace route to host | `tracert google.com` |
| `dnsqerry <host>` | Query DNS | `dnsqerry openai.com` |
| `netsh ...` | Manage network (basic placeholder) | `netsh` |
| `scandsk` | Check disk for errors | `scandsk` |
| `format <drive>` | Format a drive (virtual) | `format C:` |

### Listing Information
| Command | Description | Example |
|---------|-------------|---------|
| `list dir` or `list/dir` | List current directory contents | `list dir` |
| `list packages` or `list/packages` | List installed packages | `list packages -a` |
| `list drives` or `list/drives` | Show available drives | `list drives` |
| `list network` or `list/network` | Show active connections | `list network -a` |

### Utility Commands
| Command | Description | Example |
|---------|-------------|---------|
| `echo <text>` | Display text | `echo Hello Radiant` |
| `clear` | Clear the screen | `clear` |
| `help` | Show all available commands | `help` |
| `exit` | Exit Radiant terminal | `exit` |

---

## 4. Operators
Radiant supports operators for combining commands:
| Operator | Description | Example |
|----------|-------------|---------|
| `|` | Pipe output of one command to another | `echo Hello | echo` |
| `>` | Redirect output to a file | `echo Hi > greetings.txt` |
| `&` | Run multiple commands sequentially | `echo One & echo Two` |
| `&&` | Run next command only if previous succeeds | `mkd new && move new` |
| `||` | Run next command only if previous fails | `move notfound || echo Failed` |
| `^` | Escape special characters | `echo 2 ^| 3` |

---

## 5. Package Installation
Radiant supports external modules as `.py` files with a `register()` function.

### Example Module (`textedit.py`)
```python
def register():
    return {"textedit": run}
```

### Installing
```
install extendable_packages/vscode_nano.py
```
The module will be copied into `pkg/`, recorded, and auto-loaded on restart.

---

## 6. Virtual File System
- All files and directories are stored in a SQLite database (`data/simcmd.db`).  
- Commands like `mkd`, `move`, `copy`, and `del` manipulate this virtual file system.  
- Files created with `>` or `textedit` are persistent across sessions.  

---

## 7. Exiting Radiant
To quit:
```
exit
```
or press `Ctrl+C`.
