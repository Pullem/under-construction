with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
fixed = raw.replace(b'\r', b'')
with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(fixed)
print('Done')