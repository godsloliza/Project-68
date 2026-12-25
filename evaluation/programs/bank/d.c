#include <stdio.h>
#include <string.h>

static char id[300][30];
static int cash[300], people;

static int who(void) {
    char name[30];
    scanf("%29s", name);
    strcpy(id[people], name);
    int k = 0;
    while (strcmp(id[k], name) != 0) k++;
    return k;
}

int main(void) {
    int n, x, y, bad;
    char op[10];
    scanf("%d", &n);
    for (int i = 1; i <= n; i++) {
        scanf("%9s", op);
        x = who();
        y = 0;
        bad = x == people;
        int gone = 0, extra = 0;
        switch (op[0]) {
            case 'o':
                bad = !bad;
                if (!bad) cash[people++] = 0;
                break;
            case 'd':
                scanf("%d", &extra);
                y = x;
                break;
            case 'w':
                scanf("%d", &gone);
                break;
            case 'm':
                y = who();
                if (y == people) bad = 1;
                scanf("%d", &gone);
                extra = gone;
        }
        if (bad || cash[x] < gone) {
            puts("error");
            continue;
        }
        cash[x] -= gone;
        cash[y] += extra;
    }
    x = 0;
    for (y = 0; y < people; x += cash[y++]) printf("%s %d\n", id[y], cash[y]);
    printf("total %d\n", x);
    return 0;
}
