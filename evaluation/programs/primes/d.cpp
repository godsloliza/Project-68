#include <iostream>
#include <sstream>
#include <vector>
using namespace std;

class PrimeSource {
    vector<int> known;
    int current = 1;

    bool divisible(int n) const {
        for (int p : known) {
            if (p * p > n) break;
            if (n % p == 0) return true;
        }
        return false;
    }

public:
    int next() {
        do current++;
        while (divisible(current));
        known.push_back(current);
        return current;
    }
};

int main() {
    int low, high, total = 0;
    cin >> low >> high;
    PrimeSource source;
    ostringstream text;
    int p = source.next();
    while (p <= high) {
        if (p >= low) {
            total++;
            text << p << ' ';
        }
        p = source.next();
    }
    if (total == 0) text << "none";
    cout << text.str() << endl << "count " << total << endl;
    return 0;
}
