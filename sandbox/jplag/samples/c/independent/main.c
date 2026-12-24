#include <stdio.h>
#include <stdlib.h>

static int compare(const void *a, const void *b) {
    return *(const int *) a - *(const int *) b;
}

int main(void) {
    int n, k = 0;
    long sum = 0;
    if (scanf("%d", &n) != 1) return 1;
    int *marks = malloc(n * sizeof *marks);
    while (k < n && scanf("%d", marks + k) == 1) sum += marks[k++];
    qsort(marks, n, sizeof *marks, compare);
    for (int *p = marks; p != marks + n; ++p) printf("%d ", *p);
    puts("");
    printf("%.2f\n", n ? (double) sum / n : 0.0);
    printf("%d\n", marks[n - 1]);
    free(marks);
    return 0;
}
