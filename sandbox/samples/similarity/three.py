from collections import Counter


class Report:
    def __init__(self, data):
        self.data = sorted(data)

    def mean(self):
        return round(sum(self.data) / len(self.data), 2)

    def bars(self):
        groups = Counter(min(x // 20, 4) for x in self.data)
        return "\n".join(f"{i * 20} {'*' * groups[i]}" for i in range(5))


def load():
    size = int(input())
    while size > 0:
        yield int(input())
        size -= 1


report = Report(load())
try:
    print("average", report.mean())
    print("highest", report.data[-1])
    print(report.bars())
except ZeroDivisionError:
    print("empty")
