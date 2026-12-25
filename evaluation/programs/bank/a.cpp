#include <iostream>
#include <string>
#include <vector>

using namespace std;

vector<string> names;
vector<int> balances;

int find_account(string name) {
    for (int index = 0; index < (int) names.size(); index++) {
        if (names[index] == name) {
            return index;
        }
    }
    return -1;
}

//%%
void open_account(string name) {
    if (find_account(name) >= 0) {
        cout << "error" << endl;
    } else {
        names.push_back(name);
        balances.push_back(0);
    }
}

//%%
void deposit(string name, int amount) {
    int place = find_account(name);
    if (place < 0) {
        cout << "error" << endl;
    } else {
        balances[place] += amount;
    }
}

//%%
void withdraw(string name, int amount) {
    int place = find_account(name);
    if (place < 0 || balances[place] < amount) {
        cout << "error" << endl;
    } else {
        balances[place] -= amount;
    }
}

//%%
void move_money(string source, string target, int amount) {
    int from = find_account(source);
    int to = find_account(target);
    if (from < 0 || to < 0) {
        cout << "error" << endl;
    } else if (balances[from] < amount) {
        cout << "error" << endl;
    } else {
        balances[from] -= amount;
        balances[to] += amount;
    }
}

//%%
int main() {
    int commands;
    cin >> commands;
    for (int number = 0; number < commands; number++) {
        string action;
        string name;
        string other;
        int amount;
        cin >> action >> name;
        if (action == "open") {
            open_account(name);
        } else if (action == "deposit") {
            cin >> amount;
            deposit(name, amount);
        } else if (action == "withdraw") {
            cin >> amount;
            withdraw(name, amount);
        } else {
            cin >> other >> amount;
            move_money(name, other, amount);
        }
    }
    //@ int total = summary(); | int summary() { | return total; }
    int total = 0;
    for (int row = 0; row < (int) names.size(); row++) {
        cout << names[row] << " " << balances[row] << endl;
        total += balances[row];
    }
    //@@
    cout << "total " << total << endl;
    return 0;
}
