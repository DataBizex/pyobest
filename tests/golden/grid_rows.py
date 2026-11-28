grid = [["red", "blue"], ["blue", "red"]]
grid[1][0] = "gold"
blue = 0
for row in grid:
    for box in row:
        if box == "blue":
            blue = blue + 1
