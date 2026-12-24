#include <stdio.h>

double calcMean(int points[], int howMany) {
    int acc = 0;
    for (int a = 0; a < howMany; a++) {
        acc += points[a];
    }
    return howMany == 0 ? 0 : (double) acc / howMany;
}

int findTop(int points[], int howMany) {
    int peak = points[0];
    for (int a = 1; a < howMany; a++) {
        if (points[a] > peak) {
            peak = points[a];
        }
    }
    return peak;
}

void arrange(int points[], int howMany) {
    for (int a = 0; a < howMany - 1; a++) {
        for (int b = 0; b < howMany - 1 - a; b++) {
            if (points[b] > points[b + 1]) {
                int swapBox = points[b];
                points[b] = points[b + 1];
                points[b + 1] = swapBox;
            }
        }
    }
}

int main(void) {
    int howMany;
    int points[100];
    scanf("%d", &howMany);
    for (int a = 0; a < howMany; a++) {
        scanf("%d", &points[a]);
    }
    arrange(points, howMany);
    for (int a = 0; a < howMany; a++) {
        printf("%d ", points[a]);
    }
    printf("\n%.2f\n%d\n", calcMean(points, howMany), findTop(points, howMany));
    return 0;
}
