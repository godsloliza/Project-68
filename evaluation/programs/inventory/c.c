#include <stdio.h>
#include <string.h>

#define SLOTS 4099

static struct { char key[40]; long value; } slots[SLOTS];

static int slot(const char *key) {
    unsigned h = 5381;
    for (const char *c = key; *c; c++) h = h * 33 + (unsigned char) *c;
    h %= SLOTS;
    while (slots[h].key[0] && strcmp(slots[h].key, key)) h = (h + 1) % SLOTS;
    if (!slots[h].key[0]) strcpy(slots[h].key, key);
    return h;
}

int main(void) {
    char line[128], action[16], key[40];
    long amount;
    int total;
    fgets(line, sizeof line, stdin);
    sscanf(line, "%d", &total);
    for (int i = 0; i < total; i++) {
        fgets(line, sizeof line, stdin);
        int parts = sscanf(line, "%15s %39s %ld", action, key, &amount);
        long *value = &slots[slot(key)].value;
        if (parts == 2) {
            printf("%s %ld\n", key, *value);
            continue;
        }
        if (action[0] == 's') {
            if (*value < amount) {
                printf("not enough\n");
                continue;
            }
            printf("ok\n");
            amount = -amount;
        }
        *value += amount;
    }
    total = 0;
    for (int i = 0; i < SLOTS; i++)
        if (slots[i].value) total++;
    printf("items %d\n", total);
    return 0;
}
