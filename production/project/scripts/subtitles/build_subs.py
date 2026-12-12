import json, re, sys
sys.path.insert(0,'/tmp/claude-0/s/799893087718/scratchpad/work/tl'); import edl
L=json.load(open('/home/user/Claude-montage/production/script/lines.json')); info=json.load(open('/tmp/claude-0/s/799893087718/scratchpad/work/voicetl/lines.json'))
SPLIT={'N06':['Өйткені дастарханның берекесі — отбасының бірлігінде,','ал әр дәмнің өз орны бар.']}
def sentences(txt):
    parts=re.findall(r'[^.!?…]+[.!?…]+',txt); rest=txt[sum(len(p) for p in parts):].strip()
    if rest: parts.append(rest)
    return [p.strip() for p in parts]
def split_long(s,maxlen=58):
    if len(s)<=maxlen: return [s]
    words=s.split(); best=None
    for k in range(2,len(words)-1):
        a=' '.join(words[:k]); b=' '.join(words[k:]); pen=0 if (a.endswith((',','—')) or words[k-1]=='—') else 12
        sc=abs(len(a)-len(b))+pen
        if best is None or sc<best[0]: best=(sc,a,b)
    return split_long(best[1],maxlen)+split_long(best[2],maxlen)
def wrap(s,maxc=32):
    if len(s)<=maxc: return [s]
    words=s.split(); best=None
    for k in range(1,len(words)):
        a=' '.join(words[:k]); b=' '.join(words[k:]); sc=max(len(a),len(b))+(0 if a.endswith((',','—')) else 3)+(8 if words[k]=='—' else 0)
        if best is None or sc<best[0]: best=(sc,a,b)
    return [best[1],best[2]]
events=[]
for l in L:
    lid=l['id']; st=edl.LINE_START[lid]; inf=info[lid]; segs=inf['segs']
    sents=SPLIT.get(lid) or [p for x in sentences(l['sub']) for p in split_long(x)]
    words=[w for w in (inf.get('words') or []) if not w[0].startswith('[')]
    if words:
        k=0
        for s in sents:
            n=len(s.split()); ws=words[k:k+n]; k+=n
            events.append([st+ws[0][1]-0.05, st+ws[-1][2]+0.25, s, lid, l['speaker']])
    else:
        # distribute sentences over pause-separated segments by character share
        total=sum(len(s) for s in sents); acc=0; segb=[(a,b) for a,b in segs]
        cum=[]; 
        for s in sents: acc+=len(s); cum.append(acc/total)
        t_start=segb[0][0]; dur=segb[-1][1]-segb[0][0]; prev=t_start
        for s,c in zip(sents,cum):
            tgt=t_start+c*dur
            # snap end to nearest segment end
            end=min((b for a,b in segb), key=lambda b: abs(b-tgt))
            if end<=prev: end=tgt
            events.append([st+prev-0.05, st+end+0.25, s, lid, l['speaker']])
            nxt=[a for a,b in segb if a>=end-1e-6]; prev=nxt[0] if nxt else end
events.sort(key=lambda e:e[0])
for i in range(len(events)-1):
    if events[i][1]>events[i+1][0]-0.04: events[i][1]=events[i+1][0]-0.04
    if events[i][1]-events[i][0]<0.9: events[i][1]=min(events[i][0]+0.9,events[i+1][0]-0.04)
def ts(t,sep=','):
    h=int(t//3600); m=int(t%3600//60); s=t%60; return f'{h:02d}:{m:02d}:{int(s):02d}{sep}{int(round((s-int(s))*1000)):03d}'
with open('berekeli_dastarkhan_kk.srt','w',encoding='utf-8') as f:
    for i,(a,b,s,lid,sp) in enumerate(events,1):
        f.write(f'{i}\n{ts(a)} --> {ts(b)}\n'+'\n'.join(wrap(s))+'\n\n')
json.dump(events,open('events.json','w'),ensure_ascii=False,indent=0)
print(len(events),'events'); print(open('berekeli_dastarkhan_kk.srt',encoding='utf-8').read()[:1500])
