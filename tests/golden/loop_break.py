readings = [62, 75, -1, 90]
high = []
for r in readings:
    if r < 0:
        break
    if r < 70:
        continue
    high.append(r)
fuel = 4
while fuel > 0:
    fuel = fuel - 2
