#include <stdio.h>
#include <string.h>

char names[1000][40];
int balances[1000];
int size = 0;

int find(char *name) {
    for (int index = 0; index < size; index++) {
        if (strcmp(names[index], name) == 0) {
            return index;
        }
    }
    return -1;
}

//%%
void open_account(char *name) {
    if (find(name) >= 0) {
        printf("error\n");
    } else {
        strcpy(names[size], name);
        balances[size] = 0;
        size++;
    }
}

//%%
void deposit(char *name, int amount) {
    int place = find(name);
    if (place < 0) {
        printf("error\n");
    } else {
        balances[place] += amount;
    }
}

//%%
void withdraw(char *name, int amount) {
    int place = find(name);
    if (place < 0 || balances[place] < amount) {
        printf("error\n");
    } else {
        balances[place] -= amount;
    }
}

//%%
void move(char *source, char *target, int amount) {
    int from = find(source);
    int to = find(target);
    if (from < 0 || to < 0) {
        printf("error\n");
    } else if (balances[from] < amount) {
        printf("error\n");
    } else {
        balances[from] -= amount;
        balances[to] += amount;
    }
}

//%%
int main(void) {
    int commands;
    scanf("%d", &commands);
    for (int number = 0; number < commands; number++) {
        char action[20];
        char name[40];
        char other[40];
        int amount;
        scanf("%19s %39s", action, name);
        if (strcmp(action, "open") == 0) {
            open_account(name);
        } else if (strcmp(action, "deposit") == 0) {
            scanf("%d", &amount);
            deposit(name, amount);
        } else if (strcmp(action, "withdraw") == 0) {
            scanf("%d", &amount);
            withdraw(name, amount);
        } else {
            scanf("%39s %d", other, &amount);
            move(name, other, amount);
        }
    }
    //@ int total = summary(); | int summary(void) { | return total; }
    int total = 0;
    for (int row = 0; row < size; row++) {
        printf("%s %d\n", names[row], balances[row]);
        total += balances[row];
    }
    //@@
    printf("total %d\n", total);
    return 0;
}
