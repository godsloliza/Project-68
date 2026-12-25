#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n, m, max = INT_MIN;
    scanf("%d%d", &n, &m);
    int *v = malloc(sizeof(int) * n * m), *sum = calloc(n, sizeof(int));
    for (int i = 0; i < n * m; i++) {
        scanf("%d", v + i);
        sum[i / m] += v[i];
        if (v[i] > max) max = v[i];
    }
    for (int i = 0; i < n * m; i++)
        printf("%d%c", v[i % n * m + i / n], (i + 1) % n ? ' ' : '\n');
    printf("sums");
    for (int i = 0; i < n; i++) printf(" %d", sum[i]);
    printf("\nmax %d\n", max);
    free(v);
    free(sum);
    return 0;
}
