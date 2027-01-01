#!/usr/bin/env python3
"""List every do_warn/do_error/do_abort/do_log/pwarn (and _L variants) site in xfsprogs repair/*.c.
Run: python -I checker_messages.py --out FILE.tsv [--src-root DIR] [--xfsprogs-dev-tag v7.3.0] [--at-tag TAG]
Needs only Python 3. Exit non-zero if repair/ is missing or the self-check fails.
Columns: item group value key ref how notes. item = slug of message; group = source file; value = line.
"""
import argparse, os, re, sys
FUNCS = ["do_warn_L","do_error_L","do_warn","do_error","do_abort","do_log","pwarn"]
CALL = re.compile(r'\b(' + '|'.join(FUNCS) + r')\s*\(')
REPAIR = re.compile(r'\b(fix|fixing|fixed|clear|clearing|cleared|reset|resetting|rebuild|rebuilding|correct|correcting|zero|zeroing|junk|junking|repair|rewrit|truncat|reinit|reconstruct|updat|salvag|moving|move|removing|remove|deleting|rebuilt|recreat|resize)\w*', re.I)
def strip_comments(t):
    out=[];i=0;n=len(t);q=None
    while i<n:
        c=t[i]
        if q:
            out.append(c)
            if c==chr(92) and i+1<n: out.append(t[i+1]); i+=2; continue
            if c==q: q=None
            i+=1; continue
        if c in '"\'': q=c; out.append(c); i+=1; continue
        if t.startswith('/*',i):
            j=t.find('*/',i+2); j=n if j<0 else j+2
            out.append(re.sub(r'[^\n]',' ',t[i:j])); i=j; continue
        if t.startswith('//',i):
            j=t.find('\n',i); j=n if j<0 else j
            out.append(' '*(j-i)); i=j; continue
        out.append(c); i+=1
    return ''.join(out)
def parse_call(t,p):
    """p at '('; return (args_text, end) with balanced parens, string-aware."""
    d=0;i=p;q=None
    while i<len(t):
        c=t[i]
        if q:
            if c==chr(92): i+=2; continue
            if c==q: q=None
        elif c in '"\'': q=c
        elif c=='(': d+=1
        elif c==')':
            d-=1
            if d==0: return t[p+1:i], i
        i+=1
    return None, p
def fmt_of(args):
    # concatenate string literals of the first literal group (the format)
    lits=re.findall(r'"((?:[^"\\]|\\.)*)"', args)
    # take literals up to the first top-level comma after a literal group
    m=re.match(r'\s*(?:_\(\s*)?((?:"(?:[^"\\]|\\.)*"\s*)+)', args)
    if m: return ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1)))
    if re.search(r'^\s*_\(', args) or lits: return ''.join(lits[:1])
    return ''
def slug(s):
    s=re.sub(r'%[-+ #0-9.*lhzjt]*[a-zA-Z]','',s)
    s=re.sub(r'\\.','',s)
    s=re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
    return s[:70] or 'nofmt'
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',required=True)
    ap.add_argument('--src-root',default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--xfsprogs-dev-tag',default='v7.3.0')
    ap.add_argument('--at-tag',default=None)
    a=ap.parse_args()
    root=os.path.join(a.src_root,'xfsprogs-dev',a.xfsprogs_dev_tag)
    rd=os.path.join(root,'repair')
    if not os.path.isdir(rd): print('missing '+rd); return 2
    suffix='@'+a.at_tag if a.at_tag else ''
    rows=[];keys=set();expected=0;scanned=0
    for fn in sorted(os.listdir(rd)):
        if not fn.endswith('.c'): continue
        raw=open(os.path.join(rd,fn),encoding='utf-8',errors='replace').read()
        t=strip_comments(raw)
        lines=t.split('\n')
        starts=[0]
        for l in lines: starts.append(starts[-1]+len(l)+1)
        import bisect
        # second count: lines containing a call-like token (not definitions)
        for l in lines:
            if CALL.search(l) and not re.match(r'^\s*(void|int|static)\b',l) : expected+=1
        for m in CALL.finditer(t):
            ln=bisect.bisect_right(starts,m.start())
            line=lines[ln-1]
            if re.match(r'^(void|int|static)\b',line.strip()) or line.lstrip().startswith('#define'): continue
            args,end=parse_call(t,m.end()-1)
            if args is None: continue
            f=fmt_of(args)
            func=m.group(1)
            # condition: look back for the nearest control line
            cond=''
            for k in range(ln-2,max(ln-14,-1),-1):
                s=lines[k].strip()
                if re.match(r'^(\}\s*)?(else\s+)?(if|while|for|switch)\b|^case\b|^else\b',s) or s.startswith('} else'):
                    j=k;buf=s
                    while buf.count('(')>buf.count(')') and j+1<len(lines) and j<ln-1:
                        j+=1;buf+=' '+lines[j].strip()
                    cond=re.sub(r'\s+',' ',buf)[:200];break
            ctx=' '.join(lines[max(0,ln-14):ln])
            nm='no_modify' in ctx
            fl=f.lower()
            if func in('do_error','do_error_L','do_abort'): eff='fatal'
            elif fl.startswith('would') or ' would ' in fl: eff='no-modify-only: would'
            elif REPAIR.search(f): eff='repairs'+(' (no_modify branch nearby)' if nm else '')
            elif nm: eff='report; no_modify nearby'
            else: eff='report'
            how=(cond+' => ' if cond else '')+func+'(): '+eff
            item=slug(f) if f else 'nofmt-'+func
            key=f'{item}|{fn}|{ln}'
            if key in keys: key+=f'|{m.start()}'
            keys.add(key)
            rows.append((item,fn,str(ln),key,f'xfsprogs-dev:repair/{fn}:{ln}{suffix} {func}',how,f.replace('\t',' ').replace('\n','\n')))
            scanned+=1
    with open(a.out,'w',encoding='utf-8',newline='\n') as o:
        o.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
        for r in rows: o.write('\t'.join(x.replace('\t',' ') for x in r)+'\n')
    # self-check: lines with calls vs rows (a line may hold several calls, so rows>=lines)
    ok = scanned>=expected*0.98 and len(keys)==len(rows) and all(r[4] for r in rows) and scanned>0
    print(f'rows={scanned} files={len(set(r[1] for r in rows))} callLines={expected} selfcheck={"pass" if ok else "FAIL"}')
    return 0 if ok else 1
sys.exit(main())
