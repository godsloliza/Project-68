#include <stdio.h>
#include <string.h>

static int work[1000];

static void merge_sort(int *a, int n) {
    if (n < 2) return;
    int h = n / 2, i = 0, j = h, k = 0;
    merge_sort(a, h);
    merge_sort(a + h, n - h);
    while (i < h && j < n) work[k++] = a[i] <= a[j] ? a[i++] : a[j++];
    while (i < h) work[k++] = a[i++];
    while (j < n) work[k++] = a[j++];
    memcpy(a, work, n * sizeof(int));
}

int main(void) {
    int a[1000], n, i = 0, different;
    scanf("%d", &n);
    while (i < n) scanf("%d", &a[i++]);
    merge_sort(a, n);
    for (i = 0; i < n; i++) printf("%d ", a[i]);
    putchar('\n');
    if (n & 1) printf("median %d.0\n", a[n / 2]);
    else printf("median %.1f\n", (a[n / 2] + a[n / 2 - 1]) / 2.0);
    different = n;
    while (--n > 0) if (a[n] == a[n - 1]) different--;
    printf("unique %d\n", different);
    return 0;
}
