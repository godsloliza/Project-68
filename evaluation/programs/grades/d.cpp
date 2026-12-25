#include <iostream>
#include <queue>
#include <string>
using namespace std;

void line(const string& who, int mark) {
    char g = 'A';
    switch (mark / 10) {
        case 7: g = 'B'; break;
        case 6: g = 'C'; break;
        case 5: g = 'D'; break;
        case 4: case 3: case 2: case 1: case 0: g = 'F'; break;
    }
    cout << who << " " << g << endl;
}

int main() {
    int left, all;
    cin >> all;
    left = all;
    priority_queue<pair<int, pair<int, string>>> order;
    long total = 0;
    while (left > 0) {
        string who;
        int mark;
        cin >> who >> mark;
        line(who, mark);
        order.push({mark, {left, who}});
        total += mark;
        left--;
    }
    printf("average %.2f\n", double(total) / all);
    cout << "best " << order.top().second.second << endl;
}
