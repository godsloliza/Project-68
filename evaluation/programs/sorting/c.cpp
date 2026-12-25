#include <iostream>
#include <map>
#include <sstream>
#include <string>

int main() {
    std::map<int, int> times;
    int n;
    std::cin >> n;
    for (int i = 0, x; i < n && std::cin >> x; i++) ++times[x];
    std::ostringstream line;
    int passed = 0, low = 0, high = 0;
    for (const auto& [value, count] : times) {
        for (int k = 0; k < count; ++k) line << value << ' ';
        if (passed <= (n - 1) / 2 && (n - 1) / 2 < passed + count) low = value;
        if (passed <= n / 2 && n / 2 < passed + count) high = value;
        passed += count;
    }
    int twice = low + high;
    std::cout << line.str() << "\nmedian " << (twice < 0 ? "-" : "") << std::abs(twice) / 2
              << (twice % 2 ? ".5" : ".0") << "\nunique " << times.size() << "\n";
    return 0;
}
