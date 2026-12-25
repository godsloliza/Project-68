#include <stdio.h>

int values[1000];

//%%
void sort(int size) {
    for (int start = 0; start < size - 1; start++) {
        int smallest = start;
        for (int place = start + 1; place < size; place++) {
            if (values[place] < values[smallest]) {
                smallest = place;
            }
        }
        int kept = values[start];
        values[start] = values[smallest];
        values[smallest] = kept;
    }
}

//%%
double median(int size) {
    int middle = size / 2;
    if (size % 2 == 1) {
        return values[middle];
    }
    return (values[middle - 1] + values[middle]) / 2.0;
}

//%%
int main(void) {
    int size;
    scanf("%d", &size);
    for (int index = 0; index < size; index++) {
        scanf("%d", &values[index]);
    }
    sort(size);
    for (int item = 0; item < size; item++) {
        printf("%d ", values[item]);
    }
    printf("\nmedian %.1f\n", median(size));
    //@ int unique = count_unique(size); | int count_unique(int size) { | return unique; }
    int unique = 1;
    for (int spot = 1; spot < size; spot++) {
        if (values[spot] != values[spot - 1]) {
            unique++;
        }
    }
    //@@
    printf("unique %d\n", unique);
    return 0;
}
