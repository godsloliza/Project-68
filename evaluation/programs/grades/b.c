#include <stdio.h>
#include <string.h>

int main(void) {
    char name[64], best[64] = "";
    int n, score, top = -1;
    double sum = 0;
    scanf("%d", &n);
    for (int i = n; i--;) {
        scanf("%63s%d", name, &score);
        sum += score;
        if (score > top) {
            top = score;
            strcpy(best, name);
        }
        printf("%s %c\n", name, score < 50 ? 'F' : score >= 80 ? 'A' : "DCB"[score / 10 - 5]);
    }
    printf("average %.2f\nbest %s\n", sum / n, best);
    return 0;
}
