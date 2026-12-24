#include <stdio.h>

int main(void) {
    int n, x, sum = 0, top = -1, bins[5] = {0};
    scanf("%d", &n);
    if (!n) {
        puts("empty");
        return 0;
    }
    for (int left = n; left > 0; left--) {
        scanf("%d", &x);
        sum += x;
        top = x > top ? x : top;
        bins[x >= 80 ? 4 : x / 20]++;
    }
    printf("average %.2f\nhighest %d\n", sum / (double) n, top);
    for (int b = 0; b < 5; b++) {
        printf("%d ", b * 20);
        while (bins[b]-- > 0) putchar('*');
        putchar('\n');
    }
}
