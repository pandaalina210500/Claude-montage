import sys, os, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(__file__))
from synth import *
out = sys.argv[1]
w = lambda n, x: sf.write(os.path.join(out, n + '.wav'), x.astype(np.float32), SR, subtype='PCM_24')
w('whoosh_soft', reverb(sfx_whoosh(0.6, 400, 7000, 0.30), 0.8, 0.2))
w('whoosh_long', reverb(sfx_whoosh(0.9, 250, 8000, 0.32), 1.0, 0.25))
w('whoosh_rev', reverb(sfx_whoosh(0.7, 300, 7000, 0.28, rev=True), 0.8, 0.2))
w('pop', reverb(sfx_pop(0.28), 0.4, 0.15))
w('pop_low', reverb(sfx_pop(0.26, 600, 200), 0.4, 0.15))
w('click', sfx_click(0.20))
w('click2', np.concatenate([sfx_click(0.16, f=2600), np.zeros((int(0.06*SR),2),np.float32), sfx_click(0.12, f=3400)]))
w('keyboard', reverb(sfx_keyboard(1.3, 0.11), 0.3, 0.1))
w('notify', sfx_notify(0.16))
w('riser', reverb(sfx_riser(1.3, 0.22), 1.2, 0.3))
w('impact', sfx_impact(0.45))
w('shimmer', sfx_shimmer(1.0, 0.06, 84))
# record scratch from a short chord snippet
snip = np.zeros((int(1.6*SR),2),np.float32); place(snip, pad([53,57,60,64], 0.8, cutoff=3000, amp=0.3), 0); place(snip, epiano(65, 0.6, 0.3), 0)
w('scratch', sfx_scratch(snip, 0.45))
# tiny comedic "tick-tock" pause beat
tick = np.zeros((int(1.2*SR),2),np.float32)
place(tick, sfx_click(0.12, 0.3, 4200), 0.0); place(tick, sfx_click(0.10, -0.3, 3000), 0.5)
w('ticktock', tick)
print(sorted(os.listdir(out)))
