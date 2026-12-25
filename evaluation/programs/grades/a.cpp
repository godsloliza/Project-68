#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

//%%
string letter(int score) {
    if (score >= 80) {
        return "A";
    }
    if (score >= 70) {
        return "B";
    }
    if (score >= 60) {
        return "C";
    }
    if (score >= 50) {
        return "D";
    }
    return "F";
}

//%%
int best_index(vector<int> scores) {
    int best = 0;
    for (int place = 1; place < (int) scores.size(); place++) {
        if (scores[place] > scores[best]) {
            best = place;
        }
    }
    return best;
}

//%%
int main() {
    int amount;
    cin >> amount;
    vector<string> names(amount);
    vector<int> scores(amount);
    for (int index = 0; index < amount; index++) {
        cin >> names[index] >> scores[index];
    }
    //@ int total = report(names, scores, amount); | int report(vector<string> names, vector<int> scores, int amount) { | return total; }
    int total = 0;
    for (int row = 0; row < amount; row++) {
        cout << names[row] << " " << letter(scores[row]) << endl;
        total += scores[row];
    }
    //@@
    cout << fixed << setprecision(2);
    cout << "average " << (double) total / amount << endl;
    cout << "best " << names[best_index(scores)] << endl;
    return 0;
}
