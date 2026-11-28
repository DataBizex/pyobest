samples = {"S1": "Lab B"}
samples["S2"] = "Lab A"
samples["S1"] = "Lab C"
del samples["S2"]
lab = samples.get("S9", "none")
