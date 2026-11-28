with open("log.txt", "w") as f:
    f.write("S1 ok\n")
with open("log.txt", "a") as f:
    f.write("S2 ok\n")
with open("log.txt") as f:
    lines = f.readlines()
