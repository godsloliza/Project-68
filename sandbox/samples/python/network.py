import socket

for host in ("1.1.1.1", "host.docker.internal"):
    try:
        socket.create_connection((host, 80), timeout=0.5).close()
        print("CONNECTED")
    except OSError:
        print("blocked")
