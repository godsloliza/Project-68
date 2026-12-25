class Shop:
    def __init__(self):
        self.goods = {}
        self.actions = {"add": self.add, "sell": self.sell, "show": self.show}

    def add(self, item, amount):
        self.goods[item] = self.goods.get(item, 0) + int(amount)

    def sell(self, item, amount):
        have = self.goods.get(item, 0)
        try:
            if have < int(amount):
                raise ValueError
            self.goods[item] = have - int(amount)
            print("ok")
        except ValueError:
            print("not enough")

    def show(self, item):
        print(item, self.goods.get(item, 0))

    def run(self):
        for _ in range(int(input())):
            name, *values = input().split()
            self.actions[name](*values)
        print("items", len([v for v in self.goods.values() if v]))


Shop().run()
