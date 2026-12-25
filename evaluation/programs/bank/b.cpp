#include <iostream>
#include <list>
#include <string>
#include <unordered_map>

int main() {
    std::list<std::pair<std::string, long>> accounts;
    std::unordered_map<std::string, long*> money;
    int n;
    std::cin >> n;
    for (std::string verb, who; n-- && std::cin >> verb >> who;) {
        auto it = money.find(who);
        bool known = it != money.end();
        if (verb == "open") {
            if (known) std::cout << "error\n";
            else money[who] = &accounts.emplace_back(who, 0).second;
            continue;
        }
        std::string other = who;
        long amount;
        if (verb == "move") std::cin >> other;
        std::cin >> amount;
        auto to = money.find(other);
        if (!known || to == money.end() || (verb != "deposit" && *it->second < amount)) {
            std::cout << "error\n";
            continue;
        }
        if (verb != "deposit") *it->second -= amount;
        if (verb != "withdraw") *to->second += amount;
    }
    long total = 0;
    for (const auto& [who, amount] : accounts) {
        total += amount;
        std::cout << who << ' ' << amount << '\n';
    }
    std::cout << "total " << total << '\n';
}
