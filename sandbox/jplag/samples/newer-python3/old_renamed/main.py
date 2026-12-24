def calcMean(points):
    acc = 0
    for item in points:
        acc += item
    if len(points) == 0:
        return 0
    return acc / len(points)


def findTop(points):
    peak = points[0]
    for item in points:
        if item > peak:
            peak = item
    return peak


def arrange(points):
    howMany = len(points)
    for a in range(howMany - 1):
        for b in range(howMany - 1 - a):
            if points[b] > points[b + 1]:
                swapBox = points[b]
                points[b] = points[b + 1]
                points[b + 1] = swapBox


def main():
    howMany = int(input())
    points = []
    for a in range(howMany):
        points.append(int(input()))
    arrange(points)
    for item in points:
        print(item, end=" ")
    print()
    print(calcMean(points))
    print(findTop(points))


main()
