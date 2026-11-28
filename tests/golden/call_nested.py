def double(x):
    return x * 2


def quad(x):
    y = double(x)
    return double(y)


result = quad(3)
print(result)
