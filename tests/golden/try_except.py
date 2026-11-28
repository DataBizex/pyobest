good = []
for text in ["4", "x"]:
    try:
        good.append(int(text))
    except ValueError:
        good.append(0)
    finally:
        done = text
