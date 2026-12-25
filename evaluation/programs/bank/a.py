import sys


#%%
def open_account(accounts, name):
    if name in accounts:
        print("error")
    else:
        accounts[name] = 0


#%%
def deposit(accounts, name, amount):
    if name not in accounts:
        print("error")
    else:
        accounts[name] += amount


#%%
def withdraw(accounts, name, amount):
    if name not in accounts or accounts[name] < amount:
        print("error")
    else:
        accounts[name] -= amount


#%%
def move(accounts, source, target, amount):
    if source not in accounts or target not in accounts:
        print("error")
    elif accounts[source] < amount:
        print("error")
    else:
        accounts[source] -= amount
        accounts[target] += amount


#%%
def main():
    lines = sys.stdin.read().splitlines()
    accounts = {}
    for number in range(1, int(lines[0]) + 1):
        parts = lines[number].split()
        if parts[0] == "open":
            open_account(accounts, parts[1])
        elif parts[0] == "deposit":
            deposit(accounts, parts[1], int(parts[2]))
        elif parts[0] == "withdraw":
            withdraw(accounts, parts[1], int(parts[2]))
        else:
            move(accounts, parts[1], parts[2], int(parts[3]))
    #@ total = summary(accounts) | def summary(accounts): | return total
    total = 0
    for name in accounts:
        print(name, accounts[name])
        total += accounts[name]
    #@@
    print("total", total)


main()
