#include <algorithm>
#include <iostream>
#include <iterator>
#include <numeric>
#include <set>

int main() {
    int n;
    std::cin >> n;
    std::multiset<int> marks;
    std::copy_n(std::istream_iterator<int>(std::cin), n, std::inserter(marks, marks.end()));
    std::copy(marks.begin(), marks.end(), std::ostream_iterator<int>(std::cout, " "));
    std::cout << '\n';
    auto sum = std::accumulate(marks.begin(), marks.end(), 0.0);
    std::cout << (marks.empty() ? 0.0 : sum / marks.size()) << '\n' << *marks.rbegin() << '\n';
}
