#include <stdio.h>

typedef struct {
    int rows, cols;
    int cell[64][64];
} Matrix;

static Matrix load(void) {
    Matrix m;
    scanf("%d %d", &m.rows, &m.cols);
    int r = 0;
    while (r < m.rows) {
        int c = 0;
        while (c < m.cols) scanf("%d", &m.cell[r][c++]);
        r++;
    }
    return m;
}

static Matrix turn(const Matrix *m) {
    Matrix t = {.rows = m->cols, .cols = m->rows};
    for (int r = 0; r < t.rows; r++)
        for (int c = 0; c < t.cols; c++) t.cell[r][c] = m->cell[c][r];
    return t;
}

static int fold(const int *values, int n, int (*join)(int, int)) {
    int result = values[0];
    for (int i = 1; i < n; i++) result = join(result, values[i]);
    return result;
}

static int plus(int a, int b) { return a + b; }
static int bigger(int a, int b) { return a > b ? a : b; }

int main(void) {
    Matrix m = load(), t = turn(&m);
    int tops[64];
    for (int r = 0; r < t.rows; r++) {
        printf("%d", t.cell[r][0]);
        for (int c = 1; c < t.cols; c++) printf(" %d", t.cell[r][c]);
        putchar('\n');
    }
    printf("sums");
    for (int r = 0; r < m.rows; r++) {
        printf(" %d", fold(m.cell[r], m.cols, plus));
        tops[r] = fold(m.cell[r], m.cols, bigger);
    }
    printf("\nmax %d\n", fold(tops, m.rows, bigger));
}
