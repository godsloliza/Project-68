#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    int height, width, top = -2147483647;
    cin >> height >> width;
    vector<string> lines(width);
    string sums = "sums";
    int r = 0;
    while (r++ < height) {
        int running = 0;
        for (string& line : lines) {
            string part;
            cin >> part;
            line += part + " ";
            int value = stoi(part);
            running += value;
            top = max(top, value);
        }
        sums += " " + to_string(running);
    }
    for (const string& line : lines) cout << line << "\n";
    cout << sums << "\nmax " << top << "\n";
    return 0;
}
