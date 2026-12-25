#include <iostream>
#include <string>
#include <string_view>
#include <vector>

constexpr bool mirrored(std::string_view s) {
    if (s.size() < 2) return true;
    if ((s.front() | 32) != (s.back() | 32)) return false;
    return mirrored(s.substr(1, s.size() - 2));
}

int main() {
    std::size_t n;
    std::cin >> n;
    std::vector<std::string> words(n), good;
    for (auto& word : words) std::cin >> word;
    for (const auto& word : words) {
        std::cout << word;
        if (mirrored(word)) {
            good.push_back(word);
            std::cout << " yes" << std::endl;
        } else {
            std::cout << " no" << std::endl;
        }
    }
    std::cout << "total " << good.size() << std::endl;
}
