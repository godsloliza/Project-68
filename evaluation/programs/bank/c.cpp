#include <iostream>
#include <memory>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;

class Account {
    string id;
    int balance = 0;

public:
    explicit Account(string name) : id(move(name)) {}
    const string& name() const { return id; }
    int amount() const { return balance; }
    void change(int by) {
        if (balance + by < 0) throw invalid_argument("too little");
        balance += by;
    }
};

class Bank {
    vector<unique_ptr<Account>> accounts;

    Account* search(const string& name) const {
        for (const auto& account : accounts)
            if (account->name() == name) return account.get();
        return nullptr;
    }

public:
    void create(const string& name) {
        if (search(name)) throw invalid_argument("exists");
        accounts.push_back(make_unique<Account>(name));
    }
    Account& get(const string& name) const {
        Account* found = search(name);
        if (!found) throw invalid_argument("missing");
        return *found;
    }
    void print() const {
        int sum = 0;
        for (const auto& account : accounts) {
            cout << account->name() << " " << account->amount() << endl;
            sum += account->amount();
        }
        cout << "total " << sum << endl;
    }
};

void execute(Bank& bank) {
    string verb, one, two;
    int amount;
    cin >> verb >> one;
    if (verb == "open") return bank.create(one);
    if (verb == "move") cin >> two;
    cin >> amount;
    if (verb == "deposit") return bank.get(one).change(amount);
    if (verb == "move") {
        Account& target = bank.get(two);
        bank.get(one).change(-amount);
        target.change(amount);
    } else {
        bank.get(one).change(-amount);
    }
}

int main() {
    Bank bank;
    int n;
    cin >> n;
    for (int i = 0; i < n; i++) {
        try {
            execute(bank);
        } catch (const invalid_argument&) {
            cout << "error" << endl;
        }
    }
    bank.print();
}
