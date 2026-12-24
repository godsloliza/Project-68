#include <stdlib.h>
#include <string.h>

int main(void) {
    for (;;) {
        char *p = malloc(10 * 1024 * 1024);
        if (!p) return 1;
        memset(p, 'x', 10 * 1024 * 1024);
        __asm__ volatile("" : : "r"(p) : "memory");
    }
}
