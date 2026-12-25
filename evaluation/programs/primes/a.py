import sys


#%%
def is_prime(number):
    if number < 2:
        return False
    divisor = 2
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 1
    return True


#%%
def show(values):
    if len(values) == 0:
        print("none")
    else:
        print(" ".join(str(value) for value in values))
    print("count", len(values))


#%%
def main():
    low, high = map(int, sys.stdin.read().split())
    #@ found = collect(low, high) | def collect(low, high): | return found
    found = []
    for candidate in range(low, high + 1):
        if is_prime(candidate):
            found.append(candidate)
    #@@
    show(found)


main()
