#include <stdio.h>
#include <stdlib.h>

static int ascending(const void *a, const void *b) {
    int x = *(const int *) a, y = *(const int *) b;
    return (x > y) - (x < y);
}

int main(void) {
    int n, u = 0;
    scanf("%d", &n);
    int *v = malloc(n * sizeof *v);
    for (int *p = v; p < v + n; p++) scanf("%d", p);
    qsort(v, n, sizeof *v, ascending);
    for (int i = 0; i < n; i++) {
        printf("%d%s", v[i], i + 1 < n ? " " : "\n");
        u += i == 0 || v[i] != v[i - 1];
    }
    printf("median %.1f\nunique %d\n", (v[(n - 1) / 2] + v[n / 2]) * 0.5, u);
    free(v);
    return 0;
}
