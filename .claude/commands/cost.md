Estimate what the DigitalOcean testbed has cost so far and what remains. Read-only.

1. `cd infra/terraform-digitalocean && terraform show -json | python3 -c "import json,sys; d=json.load(sys.stdin); rs=[r for r in d.get('values',{}).get('root_module',{}).get('resources',[]) if r['type']=='digitalocean_droplet']; print(len(rs),'droplets'); [print(r['values']['name'], r['values']['size'], r['values'].get('created_at')) for r in rs]"`
2. Hourly rates: s-2vcpu-4gb $0.036/h, s-4vcpu-8gb $0.071/h (verify against the current pricing page if the author asks). Cluster ≈ $0.54/h.
3. From `created_at` and now, compute droplet-hours and the running total; add the planned remainder from docs/RUNBOOK.md (smoke 0.5 h, each campaign ≈ 7.5 h incl. overhead run, analysis needs no cluster, validation run ≈ 2 h).
4. Say whether destroying the cluster tonight and re-applying tomorrow saves money (it does whenever the gap is more than a few hours), and remind that `terraform destroy` is the author's call.
