money = {}
for _ in range(int(input())):
    action, who, *rest = input().split()
    amount = int(rest[-1]) if rest else 0
    if action == "open" and who not in money:
        money[who] = 0
        continue
    known = who in money and action != "open"
    if action == "move":
        known = known and rest[0] in money
    if not known or (action != "deposit" and money[who] < amount):
        print("error")
        continue
    money[who] += amount if action == "deposit" else -amount
    if action == "move":
        money[rest[0]] += amount
for who, amount in money.items():
    print(who, amount)
print("total", sum(money.values()))
