#include <stdbool.h>
#include <stdio.h>

typedef struct {
    int from, to, seen;
} Range;

static bool has_divisor(int n, int d) {
    if (d * d > n) return false;
    return n % d == 0 || has_divisor(n, d + 2);
}

static bool prime(int n) {
    return n == 2 || (n > 2 && n % 2 != 0 && !has_divisor(n, 3));
}

static void walk(Range *r) {
    do {
        if (prime(r->from)) {
            r->seen += 1;
            printf("%d ", r->from);
        }
    } while (++r->from <= r->to);
}

int main(void) {
    Range r = {0};
    scanf("%d %d", &r.from, &r.to);
    walk(&r);
    printf("%s\ncount %d\n", r.seen ? "" : "none", r.seen);
}
