#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char name[32]; int amount; } Item;
typedef struct { Item *items; int used, room; } Shop;

static int compare(const void *a, const void *b) {
    return strcmp(((const Item *) a)->name, ((const Item *) b)->name);
}

static Item *look(Shop *shop, char *name, int make) {
    Item key;
    strcpy(key.name, name);
    Item *hit = shop->used
        ? bsearch(&key, shop->items, shop->used, sizeof(Item), compare) : NULL;
    if (hit || !make) return hit;
    if (shop->used == shop->room) {
        shop->room = shop->room * 2 + 4;
        shop->items = realloc(shop->items, shop->room * sizeof(Item));
    }
    key.amount = 0;
    shop->items[shop->used++] = key;
    qsort(shop->items, shop->used, sizeof(Item), compare);
    return look(shop, name, 0);
}

int main(void) {
    Shop shop = {NULL, 0, 0};
    int n, amount;
    scanf("%d", &n);
    for (; n; n--) {
        char action[8], name[32];
        scanf("%s %s", action, name);
        Item *item = look(&shop, name, !strcmp(action, "add"));
        if (!strcmp(action, "show")) {
            printf("%s %d\n", name, item ? item->amount : 0);
        } else if (scanf("%d", &amount), !strcmp(action, "add")) {
            item->amount += amount;
        } else if (item && item->amount >= amount) {
            item->amount -= amount;
            puts("ok");
        } else {
            puts("not enough");
        }
    }
    int full = 0;
    while (shop.used > 0) if (shop.items[--shop.used].amount) full++;
    printf("items %d\n", full);
    free(shop.items);
}
