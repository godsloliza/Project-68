#include <iostream>
#include <vector>

int main() {
    int a, b, k = 0;
    std::cin >> a >> b;
    std::vector<bool> prime(b + 1, true);
    for (int i = 2; i * i <= b; ++i)
        if (prime[i])
            for (int j = i * i; j <= b; j += i) prime[j] = false;
    for (int i = std::max(a, 2); i <= b; ++i)
        if (prime[i]) std::cout << (k++ ? " " : "") << i;
    std::cout << (k ? "" : "none") << "\ncount " << k << '\n';
}
