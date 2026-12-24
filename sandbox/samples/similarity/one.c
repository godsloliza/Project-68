#include <stdio.h>
int read_scores(int scores[]);
double average(int scores[], int count);
void histogram(int scores[], int count, int groups[]);
/*%%*/
int read_scores(int scores[]) {
    int count = 0;
    scanf("%d", &count);
    for (int i = 0; i < count; i++) {
        scanf("%d", &scores[i]);
    }
    return count;
}
/*%%*/
double average(int scores[], int count) {
    int total = 0;
    for (int i = 0; i < count; i++) {
        total += scores[i];
    }
    if (count == 0) {
        return 0;
    }
    return (double) total / count;
}
/*%%*/
void histogram(int scores[], int count, int groups[]) {
    for (int i = 0; i < count; i++) {
        int place = scores[i] / 20;
        if (place > 4) {
            place = 4;
        }
        groups[place]++;
    }
}
/*%%*/
int main(void) {
    int scores[1000];
    int groups[5] = {0};
    int count = read_scores(scores);
    if (count == 0) {
        printf("empty\n");
        return 0;
    }
    printf("average %.2f\n", average(scores, count));
    int highest = scores[0];
    for (int i = 1; i < count; i++) {
        if (scores[i] > highest) {
            highest = scores[i];
        }
    }
    printf("highest %d\n", highest);
    histogram(scores, count, groups);
    for (int place = 0; place < 5; place++) {
        printf("%d ", place * 20);
        for (int i = 0; i < groups[place]; i++) {
            printf("*");
        }
        printf("\n");
    }
    return 0;
}
/*%%*/
