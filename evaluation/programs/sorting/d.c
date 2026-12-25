#include <stdio.h>
#include <stdlib.h>

struct tree {
    int value, times;
    struct tree *small, *big;
};

static struct tree *put(struct tree *t, int value) {
    if (t == NULL) {
        t = calloc(1, sizeof(struct tree));
        t->value = value;
    }
    if (value < t->value) t->small = put(t->small, value);
    else if (value > t->value) t->big = put(t->big, value);
    else t->times++;
    return t;
}

static int unique, order, low, high;

static void walk(const struct tree *t, int n) {
    if (!t) return;
    walk(t->small, n);
    unique++;
    for (int k = 0; k < t->times; k++, order++) {
        printf("%d ", t->value);
        if (order == (n - 1) / 2) low = t->value;
        if (order == n / 2) high = t->value;
    }
    walk(t->big, n);
}

int main(void) {
    struct tree *root = NULL;
    int n, value;
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        scanf("%d", &value);
        root = put(root, value);
    }
    walk(root, n);
    printf("\nmedian %.1f\n", (low + high) / 2.0);
    printf("unique %d\n", unique);
}
