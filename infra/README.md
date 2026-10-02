# infra/

Provisioning for the SIG-φ testbed (`docs/PROTOCOL.md` §3–4).

* `terraform/` — Hetzner Cloud: 12 × cx22 Cassandra nodes, cx22 controller,
  cpx21 workload host, private net 10.0.1.0/24 with fixed IPs, firewall.
  Writes `ansible/inventory.ini`. AWS sketch in `terraform/aws.tf.example`.
* `ansible/` — provider-agnostic deployment: OS, chrony, Cassandra 4.1.x on a
  dm-delay volume with the SIG-φ jar in shadow mode, fault prerequisites,
  cassandra-stress workload, controller. Plus `collect.yml` and `reset.yml`.

```bash
cd infra/terraform && terraform init && terraform apply
cd ../ansible && ansible-playbook site.yml
```

See the README in each directory for details, verification commands and cost.
