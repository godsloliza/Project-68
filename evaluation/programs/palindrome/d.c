#include <stdbool.h>
#include <stdio.h>
#include <string.h>

static int code(char c) {
    return c >= 'a' ? c - 'a' : c - 'A';
}

static bool mirrored(const char *s, int left, int right) {
    if (left >= right) return true;
    if (code(s[left]) != code(s[right])) return false;
    return mirrored(s, left + 1, right - 1);
}

int main(void) {
    int words, i, found = 0;
    char text[100][101];
    scanf("%d", &words);
    for (i = 0; i < words; i++) scanf("%100s", text[i]);
    for (i = 0; i < words; i++) {
        fputs(text[i], stdout);
        if (mirrored(text[i], 0, (int) strlen(text[i]) - 1)) {
            found++;
            puts(" yes");
        } else puts(" no");
    }
    return printf("total %d\n", found) < 0;
}
