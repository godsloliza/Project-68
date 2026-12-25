#include <algorithm>
#include <iostream>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, long> shelf;
    std::string what, item;
    long n, q;
    for (std::cin >> n; n > 0 && std::cin >> what >> item; --n) {
        long& have = shelf[item];
        if (what == "show") {
            std::cout << item << ' ' << have << '\n';
            continue;
        }
        std::cin >> q;
        if (what == "add") have += q;
        else if (have < q) std::cout << "not enough\n";
        else have -= q, std::cout << "ok\n";
    }
    std::cout << "items "
              << std::count_if(shelf.begin(), shelf.end(), [](auto& e) { return e.second; }) << '\n';
}
