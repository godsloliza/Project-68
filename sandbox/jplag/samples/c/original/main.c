#include <stdio.h>

double average(int scores[], int count) {
    int total = 0;
    for (int i = 0; i < count; i++) {
        total += scores[i];
    }
    return count == 0 ? 0 : (double) total / count;
}

int highest(int scores[], int count) {
    int best = scores[0];
    for (int i = 1; i < count; i++) {
        if (scores[i] > best) {
            best = scores[i];
        }
    }
    return best;
}

void sort(int scores[], int count) {
    for (int i = 0; i < count - 1; i++) {
        for (int j = 0; j < count - 1 - i; j++) {
            if (scores[j] > scores[j + 1]) {
                int temp = scores[j];
                scores[j] = scores[j + 1];
                scores[j + 1] = temp;
            }
        }
    }
}

int main(void) {
    int count;
    int scores[100];
    scanf("%d", &count);
    for (int i = 0; i < count; i++) {
        scanf("%d", &scores[i]);
    }
    sort(scores, count);
    for (int i = 0; i < count; i++) {
        printf("%d ", scores[i]);
    }
    printf("\n%.2f\n%d\n", average(scores, count), highest(scores, count));
    return 0;
}
