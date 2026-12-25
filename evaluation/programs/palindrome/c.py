from collections import deque


def test(text):
    letters = deque(text.upper())
    while len(letters) > 1:
        if letters.popleft() != letters.pop():
            return "no"
    return "yes"


n = int(input())
answers = []
while len(answers) < n:
    w = input().strip()
    answers.append((w, test(w)))
for w, a in answers:
    print(f"{w} {a}")
print(f"total {sum(1 for _, a in answers if a == 'yes')}")
