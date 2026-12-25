#include <ctype.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    char s[256];
    int n, yes = 0;
    for (scanf("%d", &n); n > 0; n--) {
        scanf("%255s", s);
        char *p = s, *q = s + strlen(s) - 1;
        while (p < q && tolower(*p) == tolower(*q)) p++, q--;
        yes += p >= q;
        printf("%s %s\n", s, p >= q ? "yes" : "no");
    }
    printf("total %d\n", yes);
    return 0;
}
