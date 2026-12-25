#include <cstdio>
#include <iostream>
#include <map>
#include <string>

int main() {
    const std::map<int, char, std::greater<int>> limits{
        {80, 'A'}, {70, 'B'}, {60, 'C'}, {50, 'D'}, {0, 'F'}};
    int n, score, top = -1;
    double sum = 0;
    std::string name, winner;
    std::cin >> n;
    for (int i = 0; i < n && std::cin >> name >> score; ++i) {
        std::cout << name << ' ' << limits.lower_bound(score)->second << '\n';
        sum += score;
        if (score > top) top = score, winner = name;
    }
    char text[40];
    std::snprintf(text, sizeof text, "average %.2f", sum / n);
    std::cout << text << "\nbest " << winner << '\n';
}
