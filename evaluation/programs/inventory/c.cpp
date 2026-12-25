#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;

struct Item {
    string name;
    int amount;
};

class Shop {
    vector<Item> items;

public:
    Item& at(const string& name) {
        for (Item& item : items)
            if (item.name == name) return item;
        items.push_back({name, 0});
        return items.back();
    }

    void take(const string& name, int amount) {
        Item& item = at(name);
        if (item.amount < amount) throw runtime_error("not enough");
        item.amount -= amount;
    }

    int kinds() const {
        int k = 0;
        for (const Item& item : items) k += item.amount > 0;
        return k;
    }
};

int main() {
    Shop shop;
    int n;
    cin >> n;
    while (n-- > 0) {
        string word, name;
        int amount = 0;
        cin >> word >> name;
        if (word != "show") cin >> amount;
        try {
            if (word[0] == 'a') {
                shop.at(name).amount += amount;
            } else if (word == "sell") {
                shop.take(name, amount);
                cout << "ok" << endl;
            } else {
                cout << name << " " << shop.at(name).amount << endl;
            }
        } catch (const runtime_error& problem) {
            cout << problem.what() << endl;
        }
    }
    cout << "items " << shop.kinds() << endl;
    return 0;
}
