#include <iostream>
#include <map>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

using Words = std::vector<std::string>;

struct State {
    std::map<std::string, int> cash;
    Words order;
};

std::optional<State> apply(State state, const Words& w) {
    auto& cash = state.cash;
    if (w[0] == "open") {
        if (!cash.emplace(w[1], 0).second) return {};
        state.order.push_back(w[1]);
        return state;
    }
    if (!cash.count(w[1])) return std::nullopt;
    const int amount = std::stoi(w.back());
    if (w[0] == "deposit") cash[w[1]] += amount;
    else if ((cash[w[1]] -= amount) < 0) return std::nullopt;
    if (w.size() == 4) {
        if (!cash.count(w[2])) return std::nullopt;
        cash[w[2]] += amount;
    }
    return state;
}

int main() {
    State state;
    std::string line, word;
    std::getline(std::cin, line);
    int left = std::stoi(line), total = 0;
    while (left-- > 0) {
        std::getline(std::cin, line);
        std::istringstream in(line);
        Words words;
        while (in >> word) words.push_back(word);
        if (auto next = apply(state, words)) state = *next;
        else std::cout << "error" << std::endl;
    }
    for (const auto& name : state.order) {
        std::cout << name << " " << state.cash[name] << std::endl;
        total += state.cash[name];
    }
    std::cout << "total " << total << std::endl;
}
