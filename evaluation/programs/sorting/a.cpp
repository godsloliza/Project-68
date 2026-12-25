#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

//%%
void sort_values(vector<int> &values) {
    int size = values.size();
    for (int start = 0; start < size - 1; start++) {
        int smallest = start;
        for (int place = start + 1; place < size; place++) {
            if (values[place] < values[smallest]) {
                smallest = place;
            }
        }
        int kept = values[start];
        values[start] = values[smallest];
        values[smallest] = kept;
    }
}

//%%
double median(vector<int> values) {
    int middle = values.size() / 2;
    if (values.size() % 2 == 1) {
        return values[middle];
    }
    return (values[middle - 1] + values[middle]) / 2.0;
}

//%%
int main() {
    int size;
    cin >> size;
    vector<int> values(size);
    for (int index = 0; index < size; index++) {
        cin >> values[index];
    }
    sort_values(values);
    for (int item = 0; item < size; item++) {
        cout << values[item] << " ";
    }
    cout << endl;
    cout << fixed << setprecision(1) << "median " << median(values) << endl;
    //@ int unique_values = count_unique(values, size); | int count_unique(vector<int> values, int size) { | return unique_values; }
    int unique_values = 1;
    for (int spot = 1; spot < size; spot++) {
        if (values[spot] != values[spot - 1]) {
            unique_values++;
        }
    }
    //@@
    cout << "unique " << unique_values << endl;
    return 0;
}
