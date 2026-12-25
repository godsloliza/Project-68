#include <iostream>
#include <map>
#include <set>
#include <string>
using namespace std;

int main() {
    int n, kinds = 0;
    multiset<string> bag;
    cin >> n;
    for (string word; n > 0; n--) {
        cin >> word;
        bag.insert(word);
    }
    map<int, set<string>> levels;
    for (auto it = bag.begin(); it != bag.end(); it = bag.upper_bound(*it)) {
        levels[-(int) bag.count(*it)].insert(*it);
        kinds++;
    }
    for (auto& level : levels) {
        for (auto& word : level.second) {
            cout << word << " " << -level.first << endl;
        }
    }
    cout << "different " << kinds << endl;
    return 0;
}
