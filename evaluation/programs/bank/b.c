#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Account {
    char id[32];
    long money;
    struct Account *next;
} Account;

int main(void) {
    Account *first = NULL, **end = &first;
    char line[200], *part[4];
    int n;
    n = atoi(fgets(line, sizeof line, stdin));
    while (n-- > 0 && fgets(line, sizeof line, stdin)) {
        int k = 0, ok = 0;
        for (char *w = strtok(line, " \r\n"); w && k < 4; w = strtok(NULL, " \r\n")) part[k++] = w;
        long amount = atol(part[k - 1]);
        Account *a = first, *b = first;
        while (a && strcmp(a->id, part[1])) a = a->next;
        if (part[0][0] == 'o' && !a) {
            a = *end = calloc(1, sizeof(Account));
            strcpy(a->id, part[1]);
            end = &a->next;
            ok = 1;
        } else if (part[0][0] == 'd' && a) {
            a->money += amount;
            ok = 1;
        } else if (part[0][0] == 'w' && a && a->money >= amount) {
            a->money -= amount;
            ok = 1;
        } else if (part[0][0] == 'm' && a && a->money >= amount) {
            while (b && strcmp(b->id, part[2])) b = b->next;
            if (b) {
                a->money -= amount;
                b->money += amount;
                ok = 1;
            }
        }
        if (!ok) puts("error");
    }
    long total = 0;
    for (Account *a = first; a; total += a->money, a = a->next)
        printf("%s %ld\n", a->id, a->money);
    printf("total %ld\n", total);
    return 0;
}
