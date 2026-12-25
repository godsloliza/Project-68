class Word:
    def __init__(self, text):
        self.text = text
        self.times = 1

    def __lt__(self, other):
        return (other.times, self.text) < (self.times, other.text)

    def __str__(self):
        return f"{self.text} {self.times}"


input()
table = {}
for text in input().split():
    try:
        table[text].times += 1
    except KeyError:
        table[text] = Word(text)
lines = [str(word) for word in sorted(table.values())]
print("\n".join(lines))
print(f"different {len(lines)}")
