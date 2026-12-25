#include <stdio.h>
#include <string.h>

//%%
void lower(char *word) {
    for (int index = 0; word[index] != 0; index++) {
        if (word[index] >= 'A' && word[index] <= 'Z') {
            word[index] = word[index] + 32;
        }
    }
}

//%%
int same_both_ways(char *word) {
    int size = strlen(word);
    for (int place = 0; place < size / 2; place++) {
        if (word[place] != word[size - 1 - place]) {
            return 0;
        }
    }
    return 1;
}

//%%
int main(void) {
    int amount;
    scanf("%d", &amount);
    //@ int total = check(amount); | int check(int amount) { | return total; }
    int total = 0;
    for (int number = 0; number < amount; number++) {
        char word[200];
        char copy[200];
        scanf("%199s", word);
        strcpy(copy, word);
        lower(copy);
        if (same_both_ways(copy)) {
            printf("%s yes\n", word);
            total++;
        } else {
            printf("%s no\n", word);
        }
    }
    //@@
    printf("total %d\n", total);
    return 0;
}
