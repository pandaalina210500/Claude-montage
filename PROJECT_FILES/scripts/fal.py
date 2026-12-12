#!/usr/bin/env python3
"""Minimal fal queue client. Usage: fal.py ENDPOINT JSON_ARGS_FILE OUT_JSON
Values of the form "@file:/path" in args are replaced by data URIs."""
import json, sys, time, base64, mimetypes, urllib.request, urllib.error
def datauri(p):
    mt = mimetypes.guess_type(p)[0] or 'application/octet-stream'
    return f"data:{mt};base64," + base64.b64encode(open(p,'rb').read()).decode()
def expand(o):
    if isinstance(o, dict): return {k: expand(v) for k,v in o.items()}
    if isinstance(o, list): return [expand(v) for v in o]
    if isinstance(o, str) and o.startswith('@file:'): return datauri(o[6:])
    return o
H = {'Authorization': 'Key dummy', 'Content-Type': 'application/json'}
def req(url, data=None, method=None):
    r = urllib.request.Request(url, data=data, headers=H, method=method)
    try:
        with urllib.request.urlopen(r, timeout=600) as f: return json.loads(f.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors='replace'); raise SystemExit(f"HTTP {e.code} {url}: {body[:2000]}")
def run(endpoint, args, poll=3, maxwait=1800):
    sub = req(f"https://queue.fal.run/{endpoint}", json.dumps(expand(args)).encode(), 'POST')
    st_url, res_url = sub['status_url'], sub['response_url']
    t0 = time.time()
    while True:
        st = req(st_url)
        if st.get('status') == 'COMPLETED': break
        if time.time()-t0 > maxwait: raise SystemExit('timeout')
        time.sleep(poll)
    return req(res_url)
if __name__ == '__main__':
    ep, argf, out = sys.argv[1:4]
    res = run(ep, json.load(open(argf)))
    json.dump(res, open(out,'w'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False)[:1500])
