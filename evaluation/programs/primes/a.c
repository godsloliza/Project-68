#include <stdio.h>

int found[20000];

//%%
int is_prime(int number) {
    if (number < 2) {
        return 0;
    }
    for (int divisor = 2; divisor * divisor <= number; divisor++) {
        if (number % divisor == 0) {
            return 0;
        }
    }
    return 1;
}

//%%
void show(int *values, int size) {
    if (size == 0) {
        printf("none");
    }
    for (int index = 0; index < size; index++) {
        printf("%d ", values[index]);
    }
    printf("\ncount %d\n", size);
}

//%%
int main(void) {
    int low;
    int high;
    scanf("%d %d", &low, &high);
    //@ int size = collect(low, high); | int collect(int low, int high) { | return size; }
    int size = 0;
    for (int candidate = low; candidate <= high; candidate++) {
        if (is_prime(candidate)) {
            found[size] = candidate;
            size++;
        }
    }
    //@@
    show(found, size);
    return 0;
}
