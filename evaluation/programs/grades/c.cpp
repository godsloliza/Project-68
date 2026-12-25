#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

struct Student {
    std::string name;
    int score = 0;

    char grade() const {
        return score >= 80 ? 'A' : score < 50 ? 'F' : char('D' - (score - 50) / 10);
    }
};

std::istream& operator>>(std::istream& in, Student& s) { return in >> s.name >> s.score; }

std::ostream& operator<<(std::ostream& out, const Student& s) {
    return out << s.name << " " << s.grade();
}

int main() {
    std::size_t n;
    std::cin >> n;
    std::vector<Student> room(n);
    for (auto& s : room) std::cin >> s;
    for (const auto& s : room) std::cout << s << "\n";
    auto sum = std::accumulate(room.begin(), room.end(), 0.0,
                               [](double t, const Student& s) { return t + s.score; });
    auto best = std::max_element(room.begin(), room.end(), [](auto& a, auto& b) {
        return a.score < b.score;
    });
    std::cout.precision(2);
    std::cout << std::fixed << "average " << sum / n << "\nbest " << best->name << "\n";
    return 0;
}
