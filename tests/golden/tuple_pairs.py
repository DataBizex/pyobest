ships = ["Atlas", "Borea"]
docks = ["D1", "D2"]
pairs = list(zip(ships, docks))
for i, (ship, dock) in enumerate(pairs):
    label = f"{i + 1}. {ship} -> {dock}"
name, number = ("A", 7)
