#include <iostream>
#include <map>
#include <string>

using namespace std;

map<string, int> stock;

//%%
void add(string name, int amount) {
    if (stock.count(name) > 0) {
        stock[name] += amount;
    } else {
        stock[name] = amount;
    }
}

//%%
void sell(string name, int amount) {
    if (stock.count(name) == 0 || stock[name] < amount) {
        cout << "not enough" << endl;
    } else {
        stock[name] -= amount;
        cout << "ok" << endl;
    }
}

//%%
void show(string name) {
    int amount = 0;
    if (stock.count(name) > 0) {
        amount = stock[name];
    }
    cout << name << " " << amount << endl;
}

//%%
int main() {
    int commands;
    cin >> commands;
    for (int number = 0; number < commands; number++) {
        string action;
        string name;
        cin >> action >> name;
        if (action == "show") {
            show(name);
        } else {
            int amount;
            cin >> amount;
            if (action == "add") {
                add(name, amount);
            } else {
                sell(name, amount);
            }
        }
    }
    //@ int left = count_left(); | int count_left() { | return left; }
    int left = 0;
    for (auto entry : stock) {
        if (entry.second > 0) {
            left++;
        }
    }
    //@@
    cout << "items " << left << endl;
    return 0;
}
