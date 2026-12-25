#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char text[48]; int times; } Word;

static int by_text(const void *a, const void *b) { return strcmp(a, b); }

static int by_times(const void *a, const void *b) {
    const Word *x = a, *y = b;
    return x->times == y->times ? strcmp(x->text, y->text) : y->times - x->times;
}

int main(void) {
    int n, k = 0;
    scanf("%d", &n);
    char (*all)[48] = malloc(n * sizeof *all);
    Word *w = calloc(n, sizeof *w);
    for (int i = 0; i < n; i++) scanf("%47s", all[i]);
    qsort(all, n, sizeof *all, by_text);
    for (int i = 0; i < n; i++) {
        if (i == 0 || strcmp(all[i], all[i - 1])) strcpy(w[k++].text, all[i]);
        w[k - 1].times++;
    }
    qsort(w, k, sizeof *w, by_times);
    for (int i = 0; i < k; i++) printf("%s %d\n", w[i].text, w[i].times);
    printf("different %d\n", k);
    free(all);
    free(w);
    return 0;
}
