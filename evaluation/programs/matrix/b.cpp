#include <algorithm>
#include <iostream>
#include <numeric>
#include <valarray>

int main() {
    std::size_t n, m;
    std::cin >> n >> m;
    std::valarray<int> v(n * m);
    for (int& x : v) std::cin >> x;
    for (std::size_t c = 0; c < m; ++c) {
        std::valarray<int> column = v[std::slice(c, n, m)];
        for (int x : column) std::cout << x << ' ';
        std::cout << '\n';
    }
    std::cout << "sums";
    for (std::size_t r = 0; r < n; ++r)
        std::cout << ' ' << std::valarray<int>(v[std::slice(r * m, m, 1)]).sum();
    std::cout << "\nmax " << v.max() << '\n';
}
