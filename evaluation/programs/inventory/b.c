#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Node {
    char *name;
    int left;
    struct Node *next;
} Node;

static Node *first;

static Node *get(const char *name) {
    for (Node *n = first; n; n = n->next)
        if (!strcmp(n->name, name)) return n;
    Node *n = malloc(sizeof(Node));
    *n = (Node) {strdup(name), 0, first};
    return first = n;
}

int main(void) {
    int n, q, kinds = 0;
    char what[8], name[64];
    scanf("%d", &n);
    while (n-- && scanf("%7s%63s", what, name) == 2) {
        Node *node = get(name);
        switch (what[1]) {
            case 'd':
                scanf("%d", &q);
                node->left += q;
                break;
            case 'e':
                scanf("%d", &q);
                puts(node->left >= q ? "ok" : "not enough");
                if (node->left >= q) node->left -= q;
                break;
            default:
                printf("%s %d\n", name, node->left);
        }
    }
    for (Node *p = first; p; p = p->next) kinds += p->left > 0;
    printf("items %d\n", kinds);
    return 0;
}
