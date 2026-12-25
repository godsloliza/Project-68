#include <iomanip>
#include <iostream>
#include <set>
#include <vector>
using namespace std;

template <typename T>
void quick(vector<T>& a, int left, int right) {
    if (left >= right) return;
    T pivot = a[(left + right) / 2];
    int i = left, j = right;
    while (i <= j) {
        while (a[i] < pivot) i++;
        while (pivot < a[j]) j--;
        if (i <= j) swap(a[i++], a[j--]);
    }
    quick(a, left, j);
    quick(a, i, right);
}

int main() {
    int n, x;
    vector<long> data;
    set<long> seen;
    cin >> n;
    while (data.size() < (size_t) n) {
        cin >> x;
        data.push_back(x);
        seen.insert(x);
    }
    quick(data, 0, n - 1);
    string gap;
    for (long value : data) {
        cout << gap << value;
        gap = " ";
    }
    double middle = data[n / 2];
    if (n % 2 == 0) middle = (middle + data[n / 2 - 1]) / 2;
    cout << "\nmedian " << fixed << setprecision(1) << middle;
    cout << "\nunique " << seen.size() << endl;
}
