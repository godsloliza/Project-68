#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    int a, b, k = 0;
    if (scanf("%d%d", &a, &b) != 2) return 1;
    char *composite = malloc(b + 2);
    memset(composite, 0, b + 2);
    composite[0] = composite[1] = 1;
    for (int i = 2; i <= b / i; ++i)
        if (!composite[i])
            for (int j = i * i; j <= b; j += i)
                composite[j] = 1;
    for (int i = a; i <= b; ++i)
        if (!composite[i])
            printf(k++ ? " %d" : "%d", i);
    puts(k ? "" : "none");
    printf("count %d\n", k);
    free(composite);
    return 0;
}
