import sys

with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Delete lines 179-192 (0-indexed) which contain the ELA frame and sensitivity
# Keep lines 178 (blank after loop) and lines from 193 onwards

# Actually, let me find the exact lines to delete
# From the earlier output:
# Line 179: 0 tabs:  (blank after loop)
# Line 180: 1 tabs: analysis_toolbar.addWidget(ela_frame) - REMOVE
# Line 181: 0 tabs:  (blank)
# Line 181: 0 tabs:  (blank)  
# Line 183: 1 tabs: analysis_toolbar.addWidget(QLabel("Empfindlichkeit:")) - KEEP
# etc.

# Let me just delete indices 179-192 (14 lines)
# This removes the ELA frame and sensitivity section

# But wait, I need to keep some lines. Let me check what the current structure is.
# From the earlier output:
# Line 179: 0 tabs:  (blank after the for loop)
# Line 180: 1 tabs: analysis_toolbar.addWidget(ela_frame) - REMOVE
# Line 181: 0 tabs:  (blank)
# Line 182: 0 tabs:  (blank)  
# Line 183: 1 tabs: analysis_toolbar.addWidget(QLabel("Empfindlichkeit:")) - KEEP
# Line 184: 0 tabs:  (blank)
# Line 185: 2 tabs: sens = QComboBox()
# etc.

# Actually, let me just delete indices 179-182 (4 lines) which are:
# 179: blank after loop
# 180: analysis_toolbar.addWidget(ela_frame) - the problematic line
# 181: blank  
# 182: blank

# And keep lines 183 onwards

del lines[179:182]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Fixed')
"