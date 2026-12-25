#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Entry {
    char *word;
    int count;
    struct Entry *next;
} Entry;

static Entry *list = NULL;

static void note(const char *word) {
    Entry **at = &list;
    while (*at != NULL) {
        int order = strcmp((*at)->word, word);
        if (order == 0) {
            (*at)->count++;
            return;
        }
        if (order > 0) break;
        at = &(*at)->next;
    }
    Entry *fresh = malloc(sizeof(Entry));
    fresh->word = strdup(word);
    fresh->count = 1;
    fresh->next = *at;
    *at = fresh;
}

int main(void) {
    char word[64];
    int n, kinds = 0, most = 0;
    scanf("%d", &n);
    while (n-- > 0) {
        scanf("%63s", word);
        note(word);
    }
    for (Entry *e = list; e; e = e->next) {
        kinds++;
        if (e->count > most) most = e->count;
    }
    for (int wanted = most; wanted >= 1; wanted--)
        for (Entry *e = list; e; e = e->next)
            if (e->count == wanted) printf("%s %d\n", e->word, e->count);
    printf("different %d\n", kinds);
    return 0;
}
