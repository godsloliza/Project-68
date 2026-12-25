#include <stdio.h>

typedef struct { char name[32]; int points; } Entry;

static void print_grade(const Entry *e) {
    char g;
    switch (e->points / 10) {
        case 10:
        case 9:
        case 8: g = 'A'; break;
        case 7: g = 'B'; break;
        case 6: g = 'C'; break;
        case 5: g = 'D'; break;
        default: g = 'F';
    }
    printf("%s %c\n", e->name, g);
}

int main(void) {
    Entry list[500];
    int count = 0, wanted;
    scanf("%d", &wanted);
    while (count < wanted && scanf("%31s %d", list[count].name, &list[count].points) == 2)
        count++;
    float total = 0;
    Entry *winner = list;
    for (Entry *e = list; e < list + count; e++) {
        print_grade(e);
        total += e->points;
        winner = e->points > winner->points ? e : winner;
    }
    printf("average %.2f\n", total / count);
    printf("best %s\n", winner->name);
}
