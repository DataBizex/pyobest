class Robot:
    def __init__(self, name, battery):
        self.name = name
        self.battery = battery

    def charge(self, amount):
        self.battery = self.battery + amount


bolt = Robot("Bolt", 80)
twin = bolt
zip_bot = Robot("Zip", 45)
twin.charge(10)
fleet = [bolt, zip_bot]
fleet[1].charge(5)
