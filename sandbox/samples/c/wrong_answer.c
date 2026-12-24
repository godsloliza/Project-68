#include <stdio.h>

int main(void) {
    int n, x;
    long long sum = 0;
    if (scanf("%d", &n) != 1) return 1;
    for (int i = 1; /* skips one number */ i < n && scanf("%d", &x) == 1; i++) sum += x;
    printf("%lld\n", sum);
    return 0;
}
