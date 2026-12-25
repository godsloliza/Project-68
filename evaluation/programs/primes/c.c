#include <stdio.h>

int main(void) {
    static int known[20000];
    int total = 0, printed = 0, first, last, n = 2;
    scanf("%d %d", &first, &last);
    while (n <= last) {
        int k = 0, divided = 0;
        while (k < total && known[k] * known[k] <= n) {
            if (n % known[k] == 0) {
                divided = 1;
                break;
            }
            k++;
        }
        if (!divided) {
            known[total++] = n;
            if (n >= first) {
                printed++;
                printf("%d ", n);
            }
        }
        n++;
    }
    if (printed == 0) printf("none");
    printf("\ncount %d\n", printed);
    return 0;
}
