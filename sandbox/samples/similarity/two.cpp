#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int &x : v) cin >> x;
    if (v.empty()) {
        cout << "empty\n";
        return 0;
    }
    cout << "average " << accumulate(v.begin(), v.end(), 0.0) / n << "\n";
    cout << "highest " << *max_element(v.begin(), v.end()) << "\n";
    int bins[5] = {};
    for (int x : v) bins[min(x / 20, 4)]++;
    for (int b = 0; b < 5; b++) cout << b * 20 << " " << string(bins[b], '*') << "\n";
}
