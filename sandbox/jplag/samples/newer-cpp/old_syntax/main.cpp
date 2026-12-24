#include <iostream>
#include <vector>
using namespace std;

double average(vector<int>& scores, int count) {
    int total = 0;
    for (int i = 0; i < count; i++) {
        total += scores[i];
    }
    return count == 0 ? 0 : (double) total / count;
}

int highest(vector<int>& scores, int count) {
    int best = scores[0];
    for (int i = 1; i < count; i++) {
        if (scores[i] > best) {
            best = scores[i];
        }
    }
    return best;
}

void sort(vector<int>& scores, int count) {
    for (int i = 0; i < count - 1; i++) {
        for (int j = 0; j < count - 1 - i; j++) {
            if (scores[j] > scores[j + 1]) {
                int temp = scores[j];
                scores[j] = scores[j + 1];
                scores[j + 1] = temp;
            }
        }
    }
}

int main() {
    int count;
    cin >> count;
    vector<int> scores(count);
    for (int i = 0; i < count; i++) {
        cin >> scores[i];
    }
    sort(scores, count);
    for (int i = 0; i < count; i++) {
        cout << scores[i] << " ";
    }
    cout << endl << average(scores, count) << endl << highest(scores, count) << endl;
    return 0;
}
