#include <iostream>
#include <vector>

using namespace std;

//%%
bool is_prime(int number) {
    if (number < 2) {
        return false;
    }
    for (int divisor = 2; divisor * divisor <= number; divisor++) {
        if (number % divisor == 0) {
            return false;
        }
    }
    return true;
}

//%%
void show(vector<int> values) {
    if (values.empty()) {
        cout << "none";
    }
    for (int index = 0; index < (int) values.size(); index++) {
        cout << values[index] << " ";
    }
    cout << endl;
    cout << "count " << values.size() << endl;
}

//%%
int main() {
    int low;
    int high;
    cin >> low >> high;
    //@ vector<int> found = collect(low, high); | vector<int> collect(int low, int high) { | return found; }
    vector<int> found;
    for (int candidate = low; candidate <= high; candidate++) {
        if (is_prime(candidate)) {
            found.push_back(candidate);
        }
    }
    //@@
    show(found);
    return 0;
}
