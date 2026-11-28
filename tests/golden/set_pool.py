ids = ["S1", "S2", "S1"]
unique = set(ids)
unique.add("S3")
both = unique & {"S2", "S9"}
