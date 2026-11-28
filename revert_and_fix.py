#!/usr/bin/env python3
with open('src/view/tabs/media_tab.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace Windows line endings with Unix
content = content.replace('\r\n', '\n').replace('\r', '\n')

# Now fix line 183 (1-indexed) which is index 182
# The line should be: \t\tanalysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))
# Find and replace it

lines = content.split('\n')
for i, line in enumerate(lines):
    if 'analysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))' in line:
        # Replace with correct 2-tab indentation
        lines[i] = '\t\tanalysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))\n'
        print(f'Fixed line {i+1}')
        break

with open('src/view/tabs/media_tab.py', 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('Fixed')