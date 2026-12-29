import platform
import socket
import uuid


def get_ip_address():
    """Try to fetch local IP address without external commands."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def get_mac_address():
    """Fetch system MAC address (in hex)."""
    try:
        mac = uuid.getnode()
        return ":".join(f"{(mac >> ele) & 0xff:02x}" for ele in range(40, -1, -8))
    except Exception:
        return "Unavailable"


def cmd_ipcfg(args, stdin, ctx):
    """Show IP configuration (Radiant version)."""
    if len(args) > 1 or (len(args) == 1 and args[0] not in ("-all", "-a")):
        bad = args[0] if args else ""
        return (f"Argument error: Invalid option '{bad}'.\nUsage: ipcfg [-all]", False)

    hostname = socket.gethostname()
    ip_addr = get_ip_address()

    if args and args[0] in ("-all", "-a"):
        mac_addr = get_mac_address()
        os_name = platform.system()
        os_version = platform.version()
        output = [
            "Radiant IP Configuration\n",
            f"   Host Name . . . . . . . . . : {hostname}",
            f"   OS . . . . . . . . . . . . . : {os_name} {os_version}",
            f"   IPv4 Address . . . . . . . . : {ip_addr}",
            f"   MAC Address  . . . . . . . . : {mac_addr}",
            "   DHCP Enabled . . . . . . . . : Yes",
            "   DNS Servers  . . . . . . . . : 8.8.8.8, 1.1.1.1",
        ]
        return ("\n".join(output), True)

    return (f"IPv4 Address: {ip_addr}", True)


def register():
    return {"ipcfg": cmd_ipcfg}
