with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
fixed = raw.replace(b'#4a90e2', b'safe_color')
with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(fixed)
print('Fixed color')