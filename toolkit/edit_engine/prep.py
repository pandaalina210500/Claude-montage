import sys,importlib; from concurrent.futures import ThreadPoolExecutor; import engine as e
J={}
for m in sys.argv[1:]:
    for L,d in e.prep_jobs(importlib.import_module(m).S_): J[(L['src'],L['t'],d,L.get('speed',1))]=(L,d)
with ThreadPoolExecutor(3) as p: list(p.map(e.prep_one,J.values()))
print('ok',len(J))
