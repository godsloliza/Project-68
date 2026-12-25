#include <iostream>
#include <stack>
#include <string>
using namespace std;

bool test(const string& text) {
    stack<char> letters;
    for (char c : text) letters.push(toupper(c));
    for (char c : text) {
        if (letters.top() != toupper(c)) return false;
        letters.pop();
    }
    return true;
}

int main() {
    int count, i = 1, found = 0;
    cin >> count;
    do {
        string text;
        cin >> text;
        string answer = "no";
        if (test(text)) {
            answer = "yes";
            ++found;
        }
        cout << text + " " + answer << endl;
    } while (++i <= count);
    cout << "total " << found << endl;
    return 0;
}
