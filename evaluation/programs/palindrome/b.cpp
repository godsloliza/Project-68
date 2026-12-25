#include <algorithm>
#include <cctype>
#include <iostream>
#include <string>

int main() {
    int n, hits = 0;
    std::string w;
    std::cin >> n;
    while (n-- && std::cin >> w) {
        std::string s = w;
        std::transform(s.begin(), s.end(), s.begin(), ::tolower);
        bool good = std::equal(s.begin(), s.begin() + s.size() / 2, s.rbegin());
        hits += good;
        std::cout << w << (good ? " yes\n" : " no\n");
    }
    std::cout << "total " << hits << '\n';
}
