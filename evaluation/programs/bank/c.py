class BankError(Exception):
    pass


class Account:
    def __init__(self, name):
        self.name = name
        self.balance = 0

    def change(self, amount):
        if self.balance + amount < 0:
            raise BankError
        self.balance += amount


class Bank:
    def __init__(self):
        self.accounts = []

    def find(self, name):
        for account in self.accounts:
            if account.name == name:
                return account
        raise BankError

    def execute(self, words):
        kind = words[0]
        if kind == "open":
            if any(a.name == words[1] for a in self.accounts):
                raise BankError
            self.accounts.append(Account(words[1]))
        elif kind == "move":
            source, target = self.find(words[1]), self.find(words[2])
            source.change(-int(words[3]))
            target.change(int(words[3]))
        else:
            sign = 1 if kind == "deposit" else -1
            self.find(words[1]).change(sign * int(words[2]))


bank = Bank()
for _ in range(int(input())):
    try:
        bank.execute(input().split())
    except BankError:
        print("error")
for a in bank.accounts:
    print(a.name, a.balance)
print("total", sum(a.balance for a in bank.accounts))
