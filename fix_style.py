with open('dashboard/dashboard.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Remove the duplicate old style block (the second <style>...</style>)
first = content.find('<style>')
second = content.find('<style>', first + 1)
if second != -1:
    end_second = content.find('</style>', second) + len('</style>')
    content = content[:second] + content[end_second:]
    print('Removed duplicate style block')
else:
    print('No duplicate found')

# Update brand markup
content = content.replace('<div class="brand">TRIKALAA</div>', '<div class="brand">TRIK<span>ALAA</span></div>')
content = content.replace('<h1>TRIKALAA</h1>', '<h1>TRIK<span>ALAA</span></h1>')

with open('dashboard/dashboard.html', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done!')
