#include <algorithm>
#include <iostream>
#include <map>
#include <utility>

class Matrix {
public:
    Matrix(int r, int c) : rows(r), cols(c) {}

    void read(std::istream& in) {
        for (int i = 0; i < rows * cols; i++) in >> cells[{i / cols, i % cols}];
    }

    Matrix turned() const {
        Matrix t(cols, rows);
        for (const auto& [where, value] : cells) t.cells[{where.second, where.first}] = value;
        return t;
    }

    int sum(int row) const {
        int s = 0;
        for (auto it = cells.lower_bound({row, 0}); it != cells.end() && it->first.first == row; ++it)
            s += it->second;
        return s;
    }

    int top() const {
        return std::max_element(cells.begin(), cells.end(), [](const auto& a, const auto& b) {
            return a.second < b.second;
        })->second;
    }

    friend std::ostream& operator<<(std::ostream& out, const Matrix& m) {
        for (const auto& [where, value] : m.cells)
            out << value << (where.second + 1 == m.cols ? "\n" : " ");
        return out;
    }

private:
    int rows, cols;
    std::map<std::pair<int, int>, int> cells;
};

int main() {
    int r, c;
    std::cin >> r >> c;
    Matrix m(r, c);
    m.read(std::cin);
    std::cout << m.turned() << "sums";
    for (int i = 0; i != r; ++i) std::cout << " " << m.sum(i);
    std::cout << "\nmax " << m.top() << std::endl;
}
