Report the state of campaign $ARGUMENTS on the controller. Read-only, all via `ssh c0`. Base path: `/opt/sigphi/results/$ARGUMENTS`.

1. `ssh c0 'pgrep -af run_campaign.py'` — is the orchestrator alive?
2. `ssh c0 'tail -n 30 /opt/sigphi/results/$ARGUMENTS/orchestrator.log'`
3. `ssh c0 "python3 - <<'PY'
import json,collections
gt=[json.loads(l) for l in open('/opt/sigphi/results/$ARGUMENTS/ground_truth.jsonl')]
man=json.load(open('/opt/sigphi/results/$ARGUMENTS/manifest.json'))
last={}
for r in gt: last[r['episode_id']]=r
c=collections.Counter(r['status'] for r in last.values())
print('planned',len(man['episodes']),'done',len(last),dict(c))
cells=collections.Counter((r['fault'],r['severity']) for r in last.values() if r['status']=='ok')
for k,v in sorted(cells.items(), key=str): print(k,v)
bad=[(r['episode_id'],r['target'],r['fault'],r['status'],r.get('notes','')) for r in last.values() if r['status']!='ok']
print('not ok:',bad)
PY"`
4. `ssh c0 'tail -n 14 /opt/sigphi/results/$ARGUMENTS/clock.jsonl'` — any `"ok": false`?
5. Estimate time remaining: (planned − done) × 4.5 min plus gates.

Then say plainly: is the campaign on track for validity (≥ 90 % ok, PROTOCOL §9)? If aborted/failed episodes cluster on one node or one fault type, say which and suggest a cause from docs/RUNBOOK.md. Do not intervene; the author decides.
