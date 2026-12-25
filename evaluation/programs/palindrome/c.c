#include <stdio.h>
#include <string.h>
#include <strings.h>

static char *reversed(const char *from, char *to) {
    size_t n = strlen(from);
    to[n] = '\0';
    while (*from) to[--n] = *from++;
    return to;
}

int main(void) {
    int n;
    char word[128], back[128];
    int result[2] = {0, 0};
    const char *answer[2] = {"no", "yes"};
    scanf("%d", &n);
    do {
        scanf("%127s", word);
        int good = strcasecmp(word, reversed(word, back)) == 0;
        result[good]++;
        printf("%s %s\n", word, answer[good]);
    } while (result[0] + result[1] < n);
    printf("total %d\n", result[1]);
    return 0;
}
