def average(scores):
    total = 0
    for value in scores:
        total += value
    if len(scores) == 0:
        return 0
    return total / len(scores)


def highest(scores):
    best = scores[0]
    for value in scores:
        if value > best:
            best = value
    return best


def sort(scores):
    count = len(scores)
    for i in range(count - 1):
        for j in range(count - 1 - i):
            if scores[j] > scores[j + 1]:
                temp = scores[j]
                scores[j] = scores[j + 1]
                scores[j + 1] = temp


def main():
    count = int(input())
    scores = []
    for i in range(count):
        scores.append(int(input()))
    sort(scores)
    for value in scores:
        print(value, end=" ")
    print()
    print(average(scores))
    print(highest(scores))


main()
