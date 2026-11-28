energy = 3
is_low = energy < 5
if is_low:
    status = "charge"
else:
    status = "ready"
if energy == 3:
    energy = energy + 2
