#include <stdio.h>

int table[100][100];

//%%
void show_turned(int rows, int columns) {
    for (int column = 0; column < columns; column++) {
        for (int row = 0; row < rows; row++) {
            printf("%d ", table[row][column]);
        }
        printf("\n");
    }
}

//%%
int largest(int rows, int columns) {
    int best = table[0][0];
    for (int line = 0; line < rows; line++) {
        for (int spot = 0; spot < columns; spot++) {
            if (table[line][spot] > best) {
                best = table[line][spot];
            }
        }
    }
    return best;
}

//%%
int main(void) {
    int rows;
    int columns;
    scanf("%d %d", &rows, &columns);
    for (int index = 0; index < rows; index++) {
        for (int item = 0; item < columns; item++) {
            scanf("%d", &table[index][item]);
        }
    }
    show_turned(rows, columns);
    printf("sums");
    //@ add_rows(rows, columns); | void add_rows(int rows, int columns) { | }
    for (int place = 0; place < rows; place++) {
        int total = 0;
        for (int cell = 0; cell < columns; cell++) {
            total += table[place][cell];
        }
        printf(" %d", total);
    }
    //@@
    printf("\n");
    printf("max %d\n", largest(rows, columns));
    return 0;
}
