#include <stdio.h>
#include <string.h>

int main(void) {
    static char w[500][32];
    int seen[500] = {0}, n, kinds = 0;
    scanf("%d", &n);
    for (int i = 0; i < n; i++) scanf("%31s", w[i]);
    for (;;) {
        int best = -1, best_count = 0;
        for (int i = 0; i < n; i++) {
            int c = 0;
            if (seen[i]) continue;
            for (int j = 0; j < n; j++) c += !strcmp(w[i], w[j]);
            if (c > best_count || (c == best_count && strcmp(w[i], w[best]) < 0)) {
                best = i;
                best_count = c;
            }
        }
        if (best < 0) break;
        kinds += 1;
        printf("%s %d\n", w[best], best_count);
        for (int j = 0; j < n; j++) if (!strcmp(w[best], w[j])) seen[j] = 1;
    }
    printf("different %d\n", kinds);
    return 0;
}
