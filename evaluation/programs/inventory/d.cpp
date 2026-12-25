#include <functional>
#include <iostream>
#include <map>
#include <sstream>
#include <string>

int main() {
    std::map<std::string, int> goods;
    using Action = std::function<void(const std::string&, int)>;
    const std::map<std::string, Action> actions{
        {"add", [&](const std::string& g, int k) { goods[g] += k; }},
        {"show", [&](const std::string& g, int) {
            auto it = goods.find(g);
            std::cout << g << " " << (it == goods.end() ? 0 : it->second) << "\n";
        }},
        {"sell", [&](const std::string& g, int k) {
            auto it = goods.find(g);
            bool possible = it != goods.end() && it->second >= k;
            if (possible && !(it->second -= k)) goods.erase(it);
            std::cout << (possible ? "ok" : "not enough") << "\n";
        }},
    };
    std::string line;
    std::getline(std::cin, line);
    for (int left = std::stoi(line); left; --left) {
        std::getline(std::cin, line);
        std::istringstream parts(line);
        std::string verb, good;
        int amount = 0;
        parts >> verb >> good >> amount;
        actions.at(verb)(good, amount);
    }
    std::cout << "items " << goods.size() << "\n";
}
