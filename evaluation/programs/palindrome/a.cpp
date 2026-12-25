#include <iostream>
#include <string>

using namespace std;

//%%
string lower(string word) {
    for (int index = 0; index < (int) word.size(); index++) {
        if (word[index] >= 'A' && word[index] <= 'Z') {
            word[index] = word[index] + 32;
        }
    }
    return word;
}

//%%
bool same_both_ways(string word) {
    int size = word.size();
    for (int place = 0; place < size / 2; place++) {
        if (word[place] != word[size - 1 - place]) {
            return false;
        }
    }
    return true;
}

//%%
int main() {
    int amount;
    cin >> amount;
    //@ int total = check(amount); | int check(int amount) { | return total; }
    int total = 0;
    for (int number = 0; number < amount; number++) {
        string word;
        cin >> word;
        if (same_both_ways(lower(word))) {
            cout << word << " yes" << endl;
            total++;
        } else {
            cout << word << " no" << endl;
        }
    }
    //@@
    cout << "total " << total << endl;
    return 0;
}
