#include <algorithm>
#include <cstdio>
#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<int> v(n);
    for (auto& x : v) std::cin >> x;
    std::sort(v.begin(), v.end());
    for (auto x : v) std::printf("%d ", x);
    std::printf("\nmedian %.1f\n", (v[n / 2] + v[(n - 1) / 2]) / 2.0);
    v.erase(std::unique(v.begin(), v.end()), v.end());
    std::printf("unique %zu\n", v.size());
}
