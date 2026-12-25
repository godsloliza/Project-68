#include <algorithm>
#include <iostream>
#include <iterator>
#include <numeric>
#include <vector>

int main() {
    int first, last;
    std::cin >> first >> last;
    std::vector<int> numbers(last - first + 1), kept;
    std::iota(numbers.begin(), numbers.end(), first);
    std::copy_if(numbers.begin(), numbers.end(), std::back_inserter(kept), [](int n) {
        if (n < 4) return n > 1;
        if (n % 2 == 0) return false;
        int d = 3;
        while (d <= n / d && n % d) d += 2;
        return d > n / d;
    });
    if (kept.empty()) std::cout << "none";
    std::copy(kept.begin(), kept.end(), std::ostream_iterator<int>(std::cout, " "));
    std::cout << "\ncount " << kept.size() << "\n";
    return 0;
}
