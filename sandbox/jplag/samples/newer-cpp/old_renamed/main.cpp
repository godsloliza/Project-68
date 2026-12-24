#include <iostream>
#include <vector>
using namespace std;

double calcMean(vector<int>& points, int howMany) {
    int acc = 0;
    for (int a = 0; a < howMany; a++) {
        acc += points[a];
    }
    return howMany == 0 ? 0 : (double) acc / howMany;
}

int findTop(vector<int>& points, int howMany) {
    int peak = points[0];
    for (int a = 1; a < howMany; a++) {
        if (points[a] > peak) {
            peak = points[a];
        }
    }
    return peak;
}

void arrange(vector<int>& points, int howMany) {
    for (int a = 0; a < howMany - 1; a++) {
        for (int b = 0; b < howMany - 1 - a; b++) {
            if (points[b] > points[b + 1]) {
                int swapBox = points[b];
                points[b] = points[b + 1];
                points[b + 1] = swapBox;
            }
        }
    }
}

int main() {
    int howMany;
    cin >> howMany;
    vector<int> points(howMany);
    for (int a = 0; a < howMany; a++) {
        cin >> points[a];
    }
    arrange(points, howMany);
    for (int a = 0; a < howMany; a++) {
        cout << points[a] << " ";
    }
    cout << endl << calcMean(points, howMany) << endl << findTop(points, howMany) << endl;
    return 0;
}
