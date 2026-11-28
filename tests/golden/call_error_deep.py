def read(robots, name):
    return robots[name]


def report(robots):
    return read(robots, "Zip")


fleet = {"Bolt": 80}
report(fleet)
