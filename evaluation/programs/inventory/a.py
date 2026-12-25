import sys


#%%
def add(stock, item, amount):
    if item in stock:
        stock[item] += amount
    else:
        stock[item] = amount


#%%
def sell(stock, item, amount):
    if item not in stock or stock[item] < amount:
        print("not enough")
        return
    stock[item] -= amount
    print("ok")


#%%
def show(stock, item):
    amount = 0
    if item in stock:
        amount = stock[item]
    print(item, amount)


#%%
def main():
    lines = sys.stdin.read().splitlines()
    stock = {}
    for number in range(1, int(lines[0]) + 1):
        parts = lines[number].split()
        if parts[0] == "add":
            add(stock, parts[1], int(parts[2]))
        elif parts[0] == "sell":
            sell(stock, parts[1], int(parts[2]))
        else:
            show(stock, parts[1])
    #@ left = count_left(stock) | def count_left(stock): | return left
    left = 0
    for item in stock:
        if stock[item] > 0:
            left += 1
    #@@
    print("items", left)


main()
