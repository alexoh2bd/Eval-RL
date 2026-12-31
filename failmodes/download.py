"""Fetch full trial archives (verifier/ctrf.json, artifacts/app) for non-Copilot failures."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

MIN_FREE_GB = 6

def fetch(r):
    out = f"datasets/tb-full/{r['arm']}"
    if os.path.isdir(f"{out}/{r['trial']}"):
        return r['trial'], 'have'
    if shutil.disk_usage('.').free < MIN_FREE_GB * 2**30:
        return r['trial'], 'skip-disk'
    p = subprocess.run(['harbor', 'trial', 'download', r['id'], '-o', out], capture_output=True, text=True)
    return r['trial'], 'ok' if p.returncode == 0 else 'err: ' + (p.stderr or p.stdout)[-200:]

if __name__ == '__main__':
    rows = json.load(open('jobs/failmodes/trials.json'))
    fail = lambda r: r['reward'] is None or r['reward'] < 1
    todo = [r for r in rows if fail(r) and 'copilot' not in r['arm']]
    refs = {}  # one passing non-Copilot trial per task with a failure, as the contrast case
    for r in sorted(rows, key=lambda r: (r['task'], r['arm'], r['trial'])):
        if not fail(r) and 'copilot' not in r['arm'] and r['task'] in {t['task'] for t in todo}:
            if os.path.isdir(f"datasets/tb-full/{r['arm']}/{r['trial']}"):
                refs[r['task']] = r
            refs.setdefault(r['task'], r)
    todo += list(refs.values())
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as ex:
        for i, (t, s) in enumerate(ex.map(fetch, todo), 1):
            print(i, len(todo), t, s, flush=True)
