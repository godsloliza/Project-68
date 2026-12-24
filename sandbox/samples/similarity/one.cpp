#include <iostream>
#include <string>
#include <vector>
std::vector<int> read_scores();
double average(const std::vector<int> &scores);
std::vector<int> histogram(const std::vector<int> &scores);
/*%%*/
std::vector<int> read_scores() {
    int count = 0;
    std::cin >> count;
    std::vector<int> scores;
    for (int i = 0; i < count; i++) {
        int score;
        std::cin >> score;
        scores.push_back(score);
    }
    return scores;
}
/*%%*/
double average(const std::vector<int> &scores) {
    double total = 0;
    for (int score : scores) {
        total += score;
    }
    if (scores.empty()) {
        return 0;
    }
    return total / scores.size();
}
/*%%*/
std::vector<int> histogram(const std::vector<int> &scores) {
    std::vector<int> groups(5, 0);
    for (int score : scores) {
        int place = score / 20;
        if (place > 4) {
            place = 4;
        }
        groups[place]++;
    }
    return groups;
}
/*%%*/
int main() {
    std::vector<int> scores = read_scores();
    if (scores.empty()) {
        std::cout << "empty" << std::endl;
        return 0;
    }
    std::cout << "average " << average(scores) << std::endl;
    int highest = scores[0];
    for (int score : scores) {
        if (score > highest) {
            highest = score;
        }
    }
    std::cout << "highest " << highest << std::endl;
    std::vector<int> groups = histogram(scores);
    for (int place = 0; place < 5; place++) {
        std::cout << place * 20 << " " << std::string(groups[place], '*') << std::endl;
    }
    return 0;
}
/*%%*/
