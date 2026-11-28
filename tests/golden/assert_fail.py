def total(readings):
    result = 0
    for r in readings:
        result = result + r
    return result


assert total([2, 3]) == 5
assert total([]) == 1, "an empty list should give 1"
