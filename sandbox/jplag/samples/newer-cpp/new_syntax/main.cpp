#include <compare>
#include <concepts>
#include <iostream>
#include <ranges>
#include <vector>

template <typename T>
concept Number = std::integral<T> || std::floating_point<T>;

struct Point {
    int x, y;
    auto operator<=>(const Point&) const = default;
};

auto twice(Number auto value) { return value * 2; }

int main() {
    std::vector<int> v{1, 2, 3, 4};
    for (int x : v | std::views::filter([](int n) { return n % 2 == 0; })) {
        std::cout << twice(x) << '\n';
    }
    Point p{.x = 1, .y = 2};
    std::cout << (p < Point{2, 1}) << '\n';
}
