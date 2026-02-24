
import socket, time

def systeminfo(args, stdin, ctx):
    import platform
    lines = [
        f"OS: {platform.system()} {platform.release()}",
        f"Python: {platform.python_version()}",
        "Radiant Terminal"
    ]
    return ("\n".join(lines), True)

def ipcfg(args, stdin, ctx):
    host = socket.gethostname()
    try:
        ip = socket.gethostbyname(host)
    except Exception:
        ip = "127.0.0.1"
    if args and args[0] == "-all":
        out = [
            f"Host Name . . . . . . . . . . . : {host}",
            f"IPv4 Address. . . . . . . . . . : {ip}",
            "DHCP Enabled. . . . . . . . . . : Yes",
            "DNS Servers . . . . . . . . . . : 8.8.8.8, 1.1.1.1"
        ]
        return ("\n".join(out), True)
    return (f"IP Address: {ip}", True)

def request(args, stdin, ctx):
    if not args:
        return ("Usage: request <host> [options]", False)
    host = args[0]
    count = 4
    if "-n" in args:
        try:
            count = int(args[args.index("-n")+1])
        except Exception:
            pass
    lines = []
    for i in range(count):
        t0 = time.time()
        try:
            socket.gethostbyname(host)
            ok = True
        except Exception:
            ok = False
        dt = int((time.time()-t0)*1000)
        if ok:
            lines.append(f"Reply from {host}: time={dt}ms")
        else:
            lines.append("Request timed out.")
        time.sleep(0.05)
    sent = count
    received = sum('Reply from' in l for l in lines)
    lost = sent - received
    lines.append(f"Ping statistics for {host}: Packets: Sent = {sent}, Received = {received}, Lost = {lost}")
    return ("\n".join(lines), True)

def tracert(args, stdin, ctx):
    if not args:
        return ("Usage: tracert <host>", False)
    host = args[0]
    hops = 5
    lines = [f"Tracing route to {host} over a maximum of {hops} hops:"]
    for i in range(1, hops+1):
        lines.append(f"  {i}\t10.0.0.{i}\t{host}\t{10+i} ms")
    return ("\n".join(lines), True)

def dnsqerry(args, stdin, ctx):
    if not args:
        return ("Usage: dnsqerry <hostname>", False)
    name = args[0]
    try:
        ip = socket.gethostbyname(name)
        return (f"Name: {name}\nAddress: {ip}", True)
    except Exception as e:
        return (f"DNS query failed: {e}", False)

def netsh(args, stdin, ctx):
    return ("netsh: command executed.", True)

def scandsk(args, stdin, ctx):
    return ("Scan complete. No errors found.", True)

def format_cmd(args, stdin, ctx):
    return ("Format complete.", True)

def register():
    return {
        "systeminfo": systeminfo,
        "ipcfg": ipcfg,
        "request": request,
        "tracert": tracert,
        "dnsqerry": dnsqerry,
        "netsh": netsh,
        "scandsk": scandsk,
        "format": format_cmd
    }
