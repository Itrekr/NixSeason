import re, sys, tomllib
from pathlib import Path
palette, template, output = map(Path, sys.argv[1:4])
season = sys.argv[4]
if season not in ('spring','summer','autumn','winter'): raise ValueError('bad season')
data = tomllib.loads(palette.read_text())
def rgb(key):
    value = data[key]
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', value): raise ValueError('bad color')
    return ', '.join(f'{int(value[i:i+2],16)/255:.5f}' for i in (1,3,5))
s = template.read_text()
for key in ('background','foreground','accent','red'):
    s=s.replace('@'+key.upper()+'@',rgb(key))
s=s.replace('@SEASON@',season.upper())
if re.search(r'@[A-Z]+@',s): raise ValueError('unresolved placeholder')
output.write_text(s)
