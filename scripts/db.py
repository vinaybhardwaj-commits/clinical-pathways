import os, json, urllib.request
def _url():
    if os.environ.get('DATABASE_URL'): return os.environ['DATABASE_URL']
    env = {}
    for l in open('/cursor/stores/store-967cef1d-59ec-45ab-8173-c6f8eb233bd6/clinical-pathways/neon.env'):
        if '=' in l:
            k, v = l.strip().split('=', 1); env[k] = v.strip("'")
    return env['DATABASE_URL']
DB = _url()
HOST = DB.split('@')[1].split('/')[0]
def q(sql, params=None):
    body = json.dumps({"query": sql, "params": params or []}).encode()
    req = urllib.request.Request("https://%s/sql" % HOST, data=body, method="POST",
        headers={"Neon-Connection-String": DB, "Content-Type": "application/json"})
    import time
    for a in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(e.read().decode()[:500])
        except Exception:
            if a == 4: raise
            time.sleep(3 * (a + 1))
def rows(sql, params=None):
    return q(sql, params).get("rows", [])
