#include <iostream>
#include <string>
#include <vector>

using namespace std;

vector<string> words;
vector<int> counts;

//%%
int find_word(string word) {
    for (int index = 0; index < (int) words.size(); index++) {
        if (words[index] == word) {
            return index;
        }
    }
    return -1;
}

//%%
bool comes_first(int one, int two) {
    if (counts[one] != counts[two]) {
        return counts[one] > counts[two];
    }
    return words[one] < words[two];
}

//%%
void exchange_places(int one, int two) {
    string kept = words[one];
    int number = counts[one];
    words[one] = words[two];
    counts[one] = counts[two];
    words[two] = kept;
    counts[two] = number;
}

//%%
int main() {
    int amount;
    cin >> amount;
    for (int item = 0; item < amount; item++) {
        string word;
        cin >> word;
        int spot = find_word(word);
        if (spot < 0) {
            words.push_back(word);
            counts.push_back(1);
        } else {
            counts[spot]++;
        }
    }
    int size = words.size();
    //@ arrange(size); | void arrange(int size) { | }
    for (int last = size - 1; last > 0; last--) {
        for (int place = 0; place < last; place++) {
            if (comes_first(place + 1, place)) {
                exchange_places(place, place + 1);
            }
        }
    }
    //@@
    for (int row = 0; row < size; row++) {
        cout << words[row] << " " << counts[row] << endl;
    }
    cout << "different " << size << endl;
    return 0;
}
