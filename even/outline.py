import re
L=open('/tmp/std_text.md').read().split('\n')
for i,l in enumerate(L,1):
    if l.startswith('#'): print(i,l[:90])
    elif l.startswith('|'):
        c=[x.strip() for x in l.strip('|').split('|')]
        if c and not re.match(r'^:?-+',c[0]): print('   ',i,c[0][:60].replace('*',''),'|',len(c),'|',sum(len(x) for x in c))
    elif l.strip() and not l.startswith('!'): print('  T',i,l[:110])
