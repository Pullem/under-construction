with open('src/view/tabs/media_tab.py', 'r') as f:
    lines = f.readlines()
line183 = lines[182]
print(repr(line183))
print(f'Length: {len(line183)}')
print(f'Tab count: {line183.count(chr(9))}')