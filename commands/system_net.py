import platform
import socket
import time


def systeminfo(args, stdin, ctx):
    if args:
        return ("Argument error: 'systeminfo' does not accept arguments.", False)
    user = ctx.get("settings", {}).get("user", "user")
    lines = [
        f"OS: {platform.system()} {platform.release()}",
        f"Python: {platform.python_version()}",
        f"User: {user}",
        "Radiant Terminal (RFLang)",
    ]
    return ("\n".join(lines), True)


def request(args, stdin, ctx):
    if not args:
        return ("Argument error: Missing host.\nUsage: request <host> [-n <count>]", False)

    host = args[0]
    if host.startswith("-"):
        return (f"Argument error: Expected <host> first, got option '{host}'.\nUsage: request <host> [-n <count>]", False)

    count = int(ctx.get("settings", {}).get("default_ping_count", "4"))
    i = 1
    while i < len(args):
        opt = args[i]
        if opt == "-n":
            if i + 1 >= len(args):
                return ("Argument error: Missing count after '-n'.\nUsage: request <host> -n <positive_integer>", False)
            try:
                count = int(args[i + 1])
                if count <= 0:
                    return ("Argument error: '-n' count must be a positive integer.", False)
            except ValueError:
                return (f"Argument error: Invalid count '{args[i + 1]}' after '-n'. Must be an integer.", False)
            i += 2
        else:
            return (f"Argument error: Unknown option '{opt}'.\nUsage: request <host> [-n <count>]", False)

    lines = []
    for _ in range(count):
        t0 = time.time()
        try:
            socket.gethostbyname(host)
            ok = True
        except Exception:
            ok = False
        dt = int((time.time() - t0) * 1000)
        if ok:
            lines.append(f"Reply from {host}: time={dt}ms")
        else:
            lines.append("Request timed out.")
        time.sleep(0.05)

    sent = count
    received = sum("Reply from" in l for l in lines)
    lost = sent - received
    lines.append(f"Ping statistics for {host}: Packets: Sent = {sent}, Received = {received}, Lost = {lost}")
    return ("\n".join(lines), True)


def tracert(args, stdin, ctx):
    if len(args) != 1 or args[0].startswith("-"):
        return ("Argument error: 'tracert' expects exactly 1 <host>.\nUsage: tracert <host>", False)
    host = args[0]
    hops = int(ctx.get("settings", {}).get("default_tracert_hops", "5"))
    lines = [f"Tracing route to {host} over a maximum of {hops} hops:"]
    for i in range(1, hops + 1):
        lines.append(f"  {i}\t10.0.0.{i}\t{host}\t{10 + i} ms")
    return ("\n".join(lines), True)


def dnsqerry(args, stdin, ctx):
    if len(args) != 1 or args[0].startswith("-"):
        return ("Argument error: 'dnsqerry' expects exactly 1 <hostname>.\nUsage: dnsqerry <hostname>", False)
    name = args[0]
    try:
        ip = socket.gethostbyname(name)
        return (f"Name: {name}\nAddress: {ip}", True)
    except Exception as e:
        return (f"DNS query failed for '{name}': {e}", False)


def netsh(args, stdin, ctx):
    return ("netsh: command executed.", True)


def scandsk(args, stdin, ctx):
    if args:
        return ("Argument error: 'scandsk' does not accept arguments.", False)
    return ("Scan complete. No errors found.", True)


def format_cmd(args, stdin, ctx):
    if len(args) > 1:
        return ("Argument error: 'format' accepts at most 1 drive argument.\nUsage: format [drive]", False)
    target = args[0] if args else "virtual drive"
    return (f"Format complete ({target}).", True)


def register():
    return {
        "systeminfo": systeminfo,
        "request": request,
        "tracert": tracert,
        "dnsqerry": dnsqerry,
        "netsh": netsh,
        "scandsk": scandsk,
        "format": format_cmd,
    }
