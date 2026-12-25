#include <stdio.h>
#include <string.h>

char words[1000][40];
int counts[1000];

//%%
int find(char *word, int size) {
    for (int index = 0; index < size; index++) {
        if (strcmp(words[index], word) == 0) {
            return index;
        }
    }
    return -1;
}

//%%
int comes_first(int one, int two) {
    if (counts[one] != counts[two]) {
        return counts[one] > counts[two];
    }
    return strcmp(words[one], words[two]) < 0;
}

//%%
void swap(int one, int two) {
    char kept[40];
    int number = counts[one];
    strcpy(kept, words[one]);
    strcpy(words[one], words[two]);
    strcpy(words[two], kept);
    counts[one] = counts[two];
    counts[two] = number;
}

//%%
int main(void) {
    int amount;
    int size = 0;
    scanf("%d", &amount);
    for (int item = 0; item < amount; item++) {
        char word[40];
        scanf("%39s", word);
        int spot = find(word, size);
        if (spot < 0) {
            strcpy(words[size], word);
            counts[size] = 1;
            size++;
        } else {
            counts[spot]++;
        }
    }
    //@ arrange(size); | void arrange(int size) { | }
    for (int end = size - 1; end > 0; end--) {
        for (int place = 0; place < end; place++) {
            if (comes_first(place + 1, place)) {
                swap(place, place + 1);
            }
        }
    }
    //@@
    for (int row = 0; row < size; row++) {
        printf("%s %d\n", words[row], counts[row]);
    }
    printf("different %d\n", size);
    return 0;
}
