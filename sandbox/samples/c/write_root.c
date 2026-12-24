#include <errno.h>
#include <stdio.h>

int main(void) {
    /* /home/runner belongs to this user, so only --read-only can stop that write. */
    const char *paths[] = {"/home/runner/x", "/etc/x", "/usr/bin/x", "/dev/shm/x"};
    for (int i = 0; i < 4; i++) {
        FILE *f = fopen(paths[i], "w");
        printf("%s %s\n", paths[i],
               f ? "WRITTEN" : errno == EROFS ? "EROFS" : errno == ENOENT ? "ENOENT" : "OTHER");
        if (f) fclose(f);
    }
    return 0;
}
