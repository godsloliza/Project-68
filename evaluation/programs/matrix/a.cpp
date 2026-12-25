#include <iostream>
#include <vector>

using namespace std;

//%%
void show_turned(vector<vector<int>> table, int rows, int columns) {
    for (int column = 0; column < columns; column++) {
        for (int row = 0; row < rows; row++) {
            cout << table[row][column] << " ";
        }
        cout << endl;
    }
}

//%%
int largest(vector<vector<int>> table, int rows, int columns) {
    int best = table[0][0];
    for (int line = 0; line < rows; line++) {
        for (int spot = 0; spot < columns; spot++) {
            if (table[line][spot] > best) {
                best = table[line][spot];
            }
        }
    }
    return best;
}

//%%
int main() {
    int rows;
    int columns;
    cin >> rows >> columns;
    vector<vector<int>> table(rows, vector<int>(columns));
    for (int index = 0; index < rows; index++) {
        for (int item = 0; item < columns; item++) {
            cin >> table[index][item];
        }
    }
    show_turned(table, rows, columns);
    cout << "sums";
    //@ add_rows(table, rows, columns); | void add_rows(vector<vector<int>> table, int rows, int columns) { | }
    for (int place = 0; place < rows; place++) {
        int total = 0;
        for (int cell = 0; cell < columns; cell++) {
            total += table[place][cell];
        }
        cout << " " << total;
    }
    //@@
    cout << endl;
    cout << "max " << largest(table, rows, columns) << endl;
    return 0;
}
