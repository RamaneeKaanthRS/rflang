import socket
import platform
import uuid

def get_ip_address():
    """Try to fetch local IP address without external commands."""
    try:
        # Create a dummy connection to detect local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # Google DNS (no data sent)
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "Unavailable"

def get_mac_address():
    """Fetch system MAC address (in hex)."""
    try:
        mac = uuid.getnode()
        mac_hex = ":".join([f"{(mac >> ele) & 0xff:02x}" for ele in range(40, -1, -8)])
        return mac_hex
    except Exception:
        return "Unavailable"

def cmd_ipcfg(args, stdin, ctx):
    """
    Show IP configuration (Radiant version).
    """
    hostname = socket.gethostname()
    ip_addr = get_ip_address()
    mac_addr = get_mac_address()
    os_name = platform.system()
    os_version = platform.version()

    output = []
    output.append("Radiant IP Configuration\n")
    output.append(f"   Host Name . . . . . . . . . : {hostname}")
    output.append(f"   OS . . . . . . . . . . . . : {os_name} {os_version}")
    output.append(f"   IPv4 Address . . . . . . . : {ip_addr}")
    output.append(f"   MAC Address  . . . . . . . : {mac_addr}")

    return ("\n".join(output), True)

def register():
    return {
        "ipcfg -a": cmd_ipcfg
    }
