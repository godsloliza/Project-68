from collections import Counter

shelf = Counter()
for _ in range(int(input())):
    match input().split():
        case ["add", item, amount]:
            shelf[item] += int(amount)
        case ["sell", item, amount] if shelf[item] >= int(amount):
            shelf[item] -= int(amount)
            print("ok")
        case ["sell", *_]:
            print("not enough")
        case ["show", item]:
            print(item, shelf[item])
print("items", len(+shelf))
