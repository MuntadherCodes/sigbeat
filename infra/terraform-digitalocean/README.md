# infra/terraform-digitalocean — the testbed on DigitalOcean

Creates the 14 droplets of PROTOCOL.md §3 in one VPC with one cloud firewall, and writes the Ansible
inventory **and** `../ansible/host_vars/<name>.yml` from the VPC addresses DigitalOcean assigned
(DigitalOcean does not let you choose private IPs, so the numbering differs from the Hetzner variant;
nothing in Ansible depends on it).

| Droplet | Size | Monthly | Hourly |
| --- | --- | --- | --- |
| n01–n12 | s-2vcpu-4gb (2 vCPU, 4 GB, 80 GB SSD) | $24 each | $0.036 |
| c0 | s-2vcpu-4gb | $24 | $0.036 |
| w0 | s-4vcpu-8gb | $48 | $0.071 |
| **total** | | **$360/month** | **≈ $0.54/hour** |

DigitalOcean bills per hour up to the monthly cap, so destroy the cluster whenever it is idle for more
than a day: three campaigns plus setup and validation is roughly 60–80 droplet-hours of the full cluster,
i.e. **$35–45** if torn down between days, or the full $360 if left running for a month. Prices are the
2025 list prices; check `doctl compute size list` or the pricing page.

```
export TF_VAR_do_token=dop_v1_...          # API token, read/write scope
cp terraform.tfvars.example terraform.tfvars   # region, ssh key path
terraform init
terraform apply                              # ~2 min; writes ../ansible/inventory.ini and host_vars/
terraform output                             # public/private IPs, ssh command for c0
...
terraform destroy                            # when the campaigns are collected
```

Notes specific to DigitalOcean:

* The VPC interface on Ubuntu droplets is `eth1` (`eth0` is public). The `faults_prereq` role finds it by
  the address in `host_vars`, so no manual setting is needed; the net fault (`tc netem`) is applied to that
  interface only, which leaves the public SSH path from your laptop untouched (the controller reaches nodes
  over the VPC, which *is* delayed during a net episode — the orchestrator's timeouts allow for that).
* `group_vars/all.yml` has `private_net_cidr: 10.0.1.0/24` (used for chrony's `allow`). If you change
  `vpc_cidr`, change that too.
* Droplets have no swap; the `common` role creates the 2 GB swapfile the memory fault needs.
* The firewall filters VPC traffic as well as public traffic, so the intra-VPC allow-all rules in `main.tf`
  are required, not decorative.
* Ubuntu 24.04 droplets need `linux-modules-extra` for `dm_delay`; the `cassandra` role installs it when
  `modprobe dm_delay` fails the first time (one extra minute on first provisioning).
* `digitalocean_project` groups the droplets in the DigitalOcean console under "sigphi" so they are easy
  to find and to confirm destroyed.
