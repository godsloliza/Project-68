#include <stdio.h>
#include <stdlib.h>

struct student {
    char name[50];
    int score;
    struct student *next;
};

static const int limits[] = {80, 70, 60, 50, 0};

static struct student *read_one(void) {
    struct student *s = malloc(sizeof *s);
    scanf("%49s %d", s->name, &s->score);
    s->next = NULL;
    return s;
}

int main(void) {
    int n, sum = 0;
    struct student *head = NULL, **tail = &head, *best;
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        *tail = read_one();
        tail = &(*tail)->next;
    }
    best = head;
    for (struct student *s = head; s != NULL; s = s->next) {
        int g = 0;
        while (s->score < limits[g]) g++;
        printf("%s %c\n", s->name, "ABCDF"[g]);
        sum += s->score;
        if (best->score < s->score) best = s;
    }
    printf("average %.2f\n", sum / (float) n);
    printf("best %s\n", best->name);
    while (head) {
        struct student *old = head;
        head = head->next;
        free(old);
    }
    return 0;
}
