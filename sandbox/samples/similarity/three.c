#include <stdio.h>
#include <stdlib.h>

struct stats {
    long sum;
    int best;
    int bins[5];
};

static int slot(int value) {
    switch (value / 20) {
        case 0: return 0;
        case 1: return 1;
        case 2: return 2;
        case 3: return 3;
        default: return 4;
    }
}

static void add(struct stats *s, int value) {
    s->sum += value;
    if (s->best < value) s->best = value;
    s->bins[slot(value)] += 1;
}

int main(void) {
    int size;
    if (scanf("%d", &size) != 1 || size <= 0) {
        puts("empty");
        return EXIT_SUCCESS;
    }
    int *data = malloc(size * sizeof *data);
    struct stats s = {0};
    int i = 0;
    while (i < size && scanf("%d", data + i) == 1) add(&s, data[i++]);
    free(data);
    printf("average %.2f\n", (double) s.sum / size);
    printf("highest %d\n", s.best);
    const char *stars = "****************************************";
    for (i = 0; i < 5; ++i) printf("%d %.*s\n", i * 20, s.bins[i], stars);
}
