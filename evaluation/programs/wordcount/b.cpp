#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <vector>

int main() {
    std::map<std::string, int> counted;
    std::string w;
    int n;
    std::cin >> n;
    while (n-- && std::cin >> w) counted[w]++;
    std::vector<std::pair<std::string, int>> order(counted.begin(), counted.end());
    std::stable_sort(order.begin(), order.end(),
                     [](const auto& a, const auto& b) { return a.second > b.second; });
    for (const auto& [word, times] : order) std::cout << word << ' ' << times << '\n';
    std::cout << "different " << order.size() << '\n';
}
