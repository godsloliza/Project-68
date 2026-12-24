#include <cstdio>
#include <map>
#include <set>
#include <string>

class Report {
    std::multiset<int> data;

public:
    void add(int value) { data.insert(value); }
    bool empty() const { return data.empty(); }
    double mean() const {
        long sum = 0;
        for (auto it = data.begin(); it != data.end(); ++it) sum += *it;
        return static_cast<double>(sum) / data.size();
    }
    int best() const { return *data.rbegin(); }
    void bars() const {
        std::map<int, int> bins;
        for (auto value : data) bins[value >= 80 ? 80 : value / 20 * 20] += 1;
        for (int start = 0; start <= 80; start += 20) {
            printf("%d %s\n", start, std::string(bins[start], '*').c_str());
        }
    }
};

int main() {
    Report report;
    int size, value;
    scanf("%d", &size);
    while (size-- > 0) {
        scanf("%d", &value);
        report.add(value);
    }
    if (report.empty()) {
        puts("empty");
    } else {
        printf("average %.2f\nhighest %d\n", report.mean(), report.best());
        report.bars();
    }
}
