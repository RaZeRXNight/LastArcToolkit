from lastarctoolkit.labelCatalogue import MonsterDefenseData, monsterLeader


def MonsterParser(text: str):
    """
    V1 Monster Parser Function
    As of current this parser works be cause the monsters are usually only on
    one page.
    """
    lines = text.splitlines()
    monsters = []
    monster = {}
    current_section = ""

    monsterLines = 1
    for index, line in enumerate(lines):
        # Looks for the CR (Which is a decent indicator we've found a monster)
        if index + 1 < len(lines) and lines[index + 1].startswith("CR "):
            # Append and Reset
            if monster:
                monsters.append(monster)
                monster = {}

            # Name new Monster
            monsterLines = 1
            monster = {"name": line}
            current_section = "Header"
            continue

        # # Assumed Where Type and Behavior Is
        # if monsterLines == 2:

        if index + 1 < len(lines) and lines[index + 1].startswith("HP"):
            current_section = "MetaData"

        splitLine = line.split(" ")
        if len(splitLine) > 1 and splitLine[0] in MonsterDefenseData:
            if "DR" in splitLine:
                monster["Threshold"] = splitLine[3]
                monster[splitLine[0]] = splitLine[1]
            else:
                monster[splitLine[0]] = str(splitLine[1:])

        monsterLines += 1
    print(monsters)
