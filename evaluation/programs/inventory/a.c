#include <stdio.h>
#include <string.h>

char items[1000][40];
int amounts[1000];
int size = 0;

int find(char *name) {
    for (int index = 0; index < size; index++) {
        if (strcmp(items[index], name) == 0) {
            return index;
        }
    }
    strcpy(items[size], name);
    amounts[size] = 0;
    size++;
    return size - 1;
}

//%%
void add(char *name, int amount) {
    int place = find(name);
    amounts[place] += amount;
}

//%%
void sell(char *name, int amount) {
    int place = find(name);
    if (amounts[place] < amount) {
        printf("not enough\n");
    } else {
        amounts[place] -= amount;
        printf("ok\n");
    }
}

//%%
void show(char *name) {
    int place = find(name);
    printf("%s %d\n", name, amounts[place]);
}

//%%
int main(void) {
    int commands;
    scanf("%d", &commands);
    for (int number = 0; number < commands; number++) {
        char action[10];
        char name[40];
        int amount = 0;
        scanf("%9s %39s", action, name);
        if (strcmp(action, "show") == 0) {
            show(name);
        } else {
            scanf("%d", &amount);
            if (strcmp(action, "add") == 0) {
                add(name, amount);
            } else {
                sell(name, amount);
            }
        }
    }
    //@ int left = count_left(); | int count_left(void) { | return left; }
    int left = 0;
    for (int spot = 0; spot < size; spot++) {
        if (amounts[spot] > 0) {
            left++;
        }
    }
    //@@
    printf("items %d\n", left);
    return 0;
}
