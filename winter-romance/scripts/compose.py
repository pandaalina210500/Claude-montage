"""Original composition 'Winter Romance' — D major, 80 BPM, 4/4, 9 bars + ring-out.
Rendered with FluidR3_GM (MIT licensed soundfont)."""
import mido, random
random.seed(7)
TPB=480; BPM=80
mid=mido.MidiFile(ticks_per_beat=TPB)
def beats(b): return int(round(b*TPB))
# note name helper
NAMES={'C':0,'C#':1,'Db':1,'D':2,'D#':3,'Eb':3,'E':4,'F':5,'F#':6,'Gb':6,'G':7,'G#':8,'Ab':8,'A':9,'A#':10,'Bb':10,'B':11}
def n(s):
    name=s[:-1]; octv=int(s[-1]); return 12*(octv+1)+NAMES[name]
events={}  # track -> list of (abs_tick, msg)
def add(tr,t,msg): events.setdefault(tr,[]).append((beats(t),msg))
def note(tr,ch,t,dur,pitch,vel,hum=0.0):
    dt=random.uniform(-hum,hum) if hum else 0
    t0=max(0,t+dt)
    add(tr,t0,mido.Message('note_on',channel=ch,note=pitch,velocity=max(1,min(127,int(vel)))))
    add(tr,t0+dur,mido.Message('note_off',channel=ch,note=pitch,velocity=0))
def cc(tr,ch,t,c,v): add(tr,t,mido.Message('control_change',channel=ch,control=c,value=int(max(0,min(127,v)))))
def prog(tr,ch,p): add(tr,0,mido.Message('program_change',channel=ch,program=p))

PIANO,STR,CELLO,CEL,VLN=0,1,2,3,4
prog('piano',PIANO,0)      # Acoustic Grand
prog('strings',STR,49)     # Slow Strings
prog('cello',CELLO,42)     # Cello
prog('celesta',CEL,8)      # Celesta
prog('violin',VLN,48)      # String Ensemble 1 (high doubling at climax)
for tr,ch,vol,pan,rev,cho in [('piano',PIANO,100,64,70,10),('strings',STR,92,54,100,30),('cello',CELLO,80,74,90,20),('celesta',CEL,62,84,110,20),('violin',VLN,70,44,100,30)]:
    cc(tr,ch,0,7,vol); cc(tr,ch,0,10,pan); cc(tr,ch,0,91,rev); cc(tr,ch,0,93,cho)

# chords per half-bar: (start_beat, length_beats, voicing for LH arpeggio, pad voicing, bass)
B=4
chords=[
 (0*B,4,['D3','A3','E4','F#4','A4'],['F#4','A4','C#5','E5'],'D2'),     # Dmaj9
 (1*B,4,['B2','F#3','D4','E4','A4'],['D4','F#4','A4','C#5'],'B1'),     # Bm(add9)/7
 (2*B,4,['G2','D3','B3','F#4','A4'],['D4','F#4','B4','E5'],'G1'),      # Gmaj9
 (3*B,2,['A2','E3','D4','E4','A4'],['D4','E4','A4','B4'],'A1'),        # Asus4
 (3*B+2,2,['A2','E3','C#4','E4','A4'],['C#4','E4','A4','B4'],'A1'),    # A(add9)
 (4*B,4,['G2','D3','B3','F#4','B4'],['D4','F#4','B4','D5'],'G1'),      # Gmaj7
 (5*B,4,['A2','E3','C#4','E4','A4'],['C#4','E4','A4','E5'],'A1'),      # A
 (6*B,4,['F#2','C#3','A3','E4','A4'],['C#4','E4','A4','C#5'],'F#1'),   # F#m7
 (7*B,2,['B2','F#3','D4','A4','B4'],['D4','F#4','A4','D5'],'B1'),      # Bm7
 (7*B+2,1,['G2','D3','B3','F#4','B4'],['D4','F#4','B4','D5'],'G1'),    # Gmaj7
 (7*B+3,1,['A2','E3','D4','G4','A4'],['D4','E4','G4','B4'],'A1'),      # A7sus4
 (8*B,6.5,['D2','A2','F#3','E4','A4'],['F#4','A4','D5','E5'],'D1'),    # Dadd9 (resolution, rings)
]
# ---- piano left hand: flowing eighth-note arpeggios
pat=[0,1,2,3,4,3,2,1]
for (st,ln,arp,pad,bass) in chords:
    final = st>=8*B
    steps=int(ln*2) if not final else 8
    for i in range(steps):
        t=st+i*0.5
        idx=pat[i%8]
        p=n(arp[idx])
        # dynamics: intro soft, build to bar 7-8, soften at end
        bar=st/B
        base=40+min(bar,7)*2.6
        if final: base=46-i*1.8
        acc= 8 if i%4==0 else (3 if i%2==0 else 0)
        dur=0.9 if not final else (2.0 if i<6 else 4.5)
        note('piano',PIANO,t,dur,p,base+acc+random.uniform(-3,3),hum=0.012)
    # low bass octave on downbeats from bar 2
    if st>=1*B:
        note('piano',PIANO,st,min(ln,4)*0.95 if not final else 6.5,n(bass)+12,44+min(st/B,7)*2)
# sustain pedal changes per chord
for (st,ln,*_ ) in chords:
    cc('piano',PIANO,max(0,st-0.02),64,0); cc('piano',PIANO,st+0.05,64,100)
cc('piano',PIANO,8*B+7,64,0)

# ---- piano right hand melody (bars 2-9)
mel=[ # (bar, beat_in_bar, dur, note)
 (1,0,0.5,'D5'),(1,0.5,0.5,'E5'),(1,1,1.5,'F#5'),(1,2.5,0.5,'A5'),(1,3,1,'F#5'),
 (2,0,0.5,'E5'),(2,0.5,0.5,'F#5'),(2,1,1,'G5'),(2,2,1,'F#5'),(2,3,1,'D5'),
 (3,0,2.5,'E5'),(3,2.5,0.5,'D5'),(3,3,1,'C#5'),
 (4,0,0.5,'D5'),(4,0.5,0.5,'E5'),(4,1,1,'F#5'),(4,2,2,'B5'),
 (5,0,1,'A5'),(5,1,0.5,'G5'),(5,1.5,0.5,'F#5'),(5,2,2,'E5'),
 (6,0,0.5,'A5'),(6,0.5,0.5,'B5'),(6,1,1.5,'C#6'),(6,2.5,0.5,'A5'),(6,3,1,'F#5'),
 (7,0,2,'D6'),(7,2,1,'B5'),(7,3,1,'A5'),
 (8,0,4.5,'F#5'),
]
for bar,bt,d,p in mel:
    t=bar*B+bt
    v=58+ (bar-1)*2.2 + (6 if bt==0 else 0)
    if bar==7: v+=4
    if bar==8: v=56
    note('piano',PIANO,t,d*0.97,n(p),v,hum=0.01)
    if bar in (6,7):  # octave doubling at climax, softer
        note('piano',PIANO,t,d*0.97,n(p)-12,v-18,hum=0.01)
# final high answer
note('piano',PIANO,8*B+2,3.5,n('A5'),40); note('piano',PIANO,8*B+2.5,3.0,n('D6'),36)

# ---- slow strings pad (bar 2 onwards) with expression swell
for (st,ln,arp,pad,bass) in chords:
    if st<1*B: continue
    for p in pad: note('strings',STR,st,ln if st<8*B else 6.5,n(p),70)
# expression automation (CC11) every 1/4 beat
def expr_curve(t):
    # beats: 4->bar2 start
    pts=[(0,0),(4,30),(8,52),(12,62),(16,78),(20,88),(24,100),(28,108),(31,100),(32,92),(34,70),(36,45),(38.5,20)]
    for (a,va),(b,vb) in zip(pts,pts[1:]):
        if a<=t<=b: return va+(vb-va)*(t-a)/(b-a)
    return pts[-1][1]
t=0
while t<=38.5:
    cc('strings',STR,t,11,expr_curve(t)); t+=0.25
# ---- cello: long roots from bar 5, swelling
for (st,ln,arp,pad,bass) in chords:
    if st<4*B: continue
    note('cello',CELLO,st,ln if st<8*B else 6.5,n(bass)+12,68)
t=16
while t<=38.5:
    cc('cello',CELLO,t,11,min(110,max(0,expr_curve(t)+5))); t+=0.25
# ---- violins doubling melody softly at climax bars 6-7 (one octave up? same octave, legato)
for bar,bt,d,p in mel:
    if bar in (6,7):
        note('violin',VLN,bar*B+bt,d,n(p),52)
t=23.5
while t<=33:
    v=0 if t<24 else (min(85,(t-24)*25) if t<26 else (85 if t<30 else max(0,85-(t-30)*40)))
    cc('violin',VLN,t,11,v); t+=0.25
# ---- celesta sparkles (winter fairytale): sparse, high
sp=[(0.5,'A6',38),(1.5,'F#6',34),(2.5,'E6',32),(3.25,'D7',28),
    (15.5,'B6',30),(16.5,'F#6',28),
    (24.75,'C#7',26),(25.5,'E7',24),
    (32.0,'F#6',34),(33.0,'A6',30),(34.0,'D7',26),(35.0,'E7',22)]
for t,p,v in sp: note('celesta',CEL,t,1.8,n(p),v)

tempo=mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(BPM))
for name,evs in events.items():
    tr=mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage('track_name',name=name,time=0))
    if name=='piano': tr.append(tempo)
    evs.sort(key=lambda e:(e[0], 0 if e[1].type=='note_off' else 1))
    last=0
    for at,msg in evs:
        tr.append(msg.copy(time=at-last)); last=at
mid.save('/tmp/claude-0/s/852716883331/scratchpad/music/winter_romance.mid')
print('ok', mid.length)
