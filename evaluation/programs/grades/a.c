#include <stdio.h>

char names[1000][40];
int scores[1000];

//%%
char letter(int score) {
    if (score >= 80) {
        return 'A';
    }
    if (score >= 70) {
        return 'B';
    }
    if (score >= 60) {
        return 'C';
    }
    if (score >= 50) {
        return 'D';
    }
    return 'F';
}

//%%
int best_index(int amount) {
    int best = 0;
    for (int place = 1; place < amount; place++) {
        if (scores[place] > scores[best]) {
            best = place;
        }
    }
    return best;
}

//%%
int main(void) {
    int amount;
    scanf("%d", &amount);
    for (int index = 0; index < amount; index++) {
        scanf("%39s %d", names[index], &scores[index]);
    }
    //@ int total = report(amount); | int report(int amount) { | return total; }
    int total = 0;
    for (int row = 0; row < amount; row++) {
        printf("%s %c\n", names[row], letter(scores[row]));
        total += scores[row];
    }
    //@@
    printf("average %.2f\n", (double) total / amount);
    printf("best %s\n", names[best_index(amount)]);
    return 0;
}
