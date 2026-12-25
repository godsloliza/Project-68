#include <iostream>
#include <queue>
#include <string>
#include <unordered_map>

struct Word {
    std::string text;
    int times;

    bool operator<(const Word& other) const {
        if (times == other.times) return text > other.text;
        return times < other.times;
    }
};

class Counter {
    std::unordered_map<std::string, int> table;

public:
    void read(std::istream& in, int left) {
        if (left == 0) return;
        std::string text;
        in >> text;
        auto [it, fresh] = table.try_emplace(text, 1);
        if (!fresh) it->second += 1;
        read(in, left - 1);
    }

    void print(std::ostream& out) const {
        std::priority_queue<Word> order;
        for (const auto& entry : table) order.push(Word{entry.first, entry.second});
        while (!order.empty()) {
            Word top = order.top();
            order.pop();
            out << top.text << " " << top.times << "\n";
        }
        out << "different " << table.size() << "\n";
    }
};

int main() {
    int n;
    Counter counter;
    std::cin >> n;
    counter.read(std::cin, n);
    counter.print(std::cout);
}
