labs = ["Lab A", "Lab B", "Lab A"]
counts = {}
for lab in labs:
    counts[lab] = counts.get(lab, 0) + 1
for lab, n in counts.items():
    counts[lab] = n * 10
for lab in counts.copy():
    if counts[lab] < 15:
        del counts[lab]
