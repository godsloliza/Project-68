#include <stdio.h>
#include <string.h>

int main(void) {
    static char lines[100][2000];
    char sums[2000] = "sums", part[20];
    int n, m, value, top = 0, any = 0;
    scanf("%d %d", &n, &m);
    for (int r = 0; r < n; r++) {
        int sum = 0;
        for (int c = 0; c < m; c++) {
            scanf("%19s", part);
            sscanf(part, "%d", &value);
            strcat(strcat(lines[c], part), " ");
            sum += value;
            if (!any || value > top) {
                top = value;
                any = 1;
            }
        }
        sprintf(part, " %d", sum);
        strcat(sums, part);
    }
    for (int c = 0; c < m; c++) puts(lines[c]);
    puts(sums);
    printf("max %d\n", top);
    return 0;
}
