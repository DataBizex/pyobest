def countdown(n):
    if n == 0:
        return 0
    return countdown(n - 1)


done = countdown(3)
