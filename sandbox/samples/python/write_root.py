import errno

# /home/runner belongs to this user, so only --read-only can stop that write.
for path in ("/home/runner/x", "/etc/x", "/usr/bin/x", "/dev/shm/x"):
    try:
        with open(path, "w") as f:
            f.write("x")
        print(path, "WRITTEN")
    except OSError as e:
        print(path, errno.errorcode[e.errno])
