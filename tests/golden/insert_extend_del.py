crates = ["A", "C"]
crates.insert(1, "B")
crates.extend(["D", "E"])
del crates[0]
crates[0] = "Z"
