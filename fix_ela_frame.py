with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Add the ELA frame creation before line 180 (index 179)
# The ELA frame needs to be created with its stylesheet and layout

ela_frame_bytes = (
    b'\n'
    b'\t\t# ELA-Button und Qualit'\xe4t-Regler in einem Rahmen gruppieren\n'
    b'\t\tela_frame = QWidget()\n'
    b'\t\tela_frame.setStyleSheet(\n'
    b'\t\t\t"QWidget {"\n'
    b'\t\t\t\tborder: 2px solid #4a90e2;\n'
    b'\t\t\t\tborder-radius: 6px;\n'
    b'\t\t\t\tbackground-color: #2c3e50;\n'
    b'\t\t\t}"\n'
    b'\t\t)\n'
    b'\t\tela_layout = QHBoxLayout(ela_frame)\n'
    b'\t\tela_layout.setContentsMargins(6, 6, 6, 6)\n'
    b'\n'
)

# Insert before line 180 (index 179)
insert_pos = 179
new_lines = lines[:insert_pos] + ela_frame_bytes + lines[insert_pos:]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(new_lines))
print('Added ELA frame creation')