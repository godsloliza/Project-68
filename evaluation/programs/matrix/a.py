import sys


#%%
def transpose(table, rows, columns):
    turned = []
    for column in range(columns):
        line = []
        for row in range(rows):
            line.append(table[row][column])
        turned.append(line)
    return turned


#%%
def largest(table):
    best = table[0][0]
    for line in table:
        for value in line:
            if value > best:
                best = value
    return best


#%%
def show(table):
    for line in table:
        print(" ".join(map(str, line)))


#%%
def main():
    numbers = list(map(int, sys.stdin.read().split()))
    rows = numbers[0]
    columns = numbers[1]
    table = []
    for index in range(rows):
        begin = 2 + index * columns
        table.append(numbers[begin:begin + columns])
    show(transpose(table, rows, columns))
    #@ sums = add_rows(table, rows, columns) | def add_rows(table, rows, columns): | return sums
    sums = []
    for place in range(rows):
        total = 0
        for cell in range(columns):
            total += table[place][cell]
        sums.append(str(total))
    #@@
    print("sums", " ".join(sums))
    print("max", largest(table))


main()
