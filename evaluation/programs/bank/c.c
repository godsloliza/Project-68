#include <stdbool.h>
#include <stdio.h>
#include <string.h>

typedef struct { char name[24]; int balance; } Account;
typedef struct { Account list[256]; int count; } Bank;

static Account *lookup(Bank *bank, const char *name) {
    int i = bank->count;
    while (i-- > 0)
        if (strcmp(bank->list[i].name, name) == 0) return &bank->list[i];
    return NULL;
}

static bool change(Account *account, int amount) {
    if (!account || account->balance + amount < 0) return false;
    account->balance += amount;
    return true;
}

static bool transfer(Account *from, Account *to, int amount) {
    return to && change(from, -amount) && change(to, amount);
}

static bool create(Bank *bank, const char *name) {
    if (lookup(bank, name)) return false;
    Account *fresh = &bank->list[bank->count++];
    strcpy(fresh->name, name);
    fresh->balance = 0;
    return true;
}

static bool step(Bank *bank) {
    char verb[12], one[24], two[24];
    int amount;
    scanf("%11s %23s", verb, one);
    if (!strcmp(verb, "open")) return create(bank, one);
    if (!strcmp(verb, "move")) {
        scanf("%23s %d", two, &amount);
        return transfer(lookup(bank, one), lookup(bank, two), amount);
    }
    scanf("%d", &amount);
    return change(lookup(bank, one), !strcmp(verb, "deposit") ? amount : -amount);
}

int main(void) {
    static Bank bank;
    int n, sum = 0;
    for (scanf("%d", &n); n; n--)
        if (!step(&bank)) printf("error\n");
    for (int i = 0; i < bank.count; i++) {
        printf("%s %d\n", bank.list[i].name, bank.list[i].balance);
        sum += bank.list[i].balance;
    }
    printf("total %d\n", sum);
}
