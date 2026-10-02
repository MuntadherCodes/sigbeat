# SIG-φ testbed — Terraform (Hetzner Cloud)

Provisions the 14-VM testbed of `docs/PROTOCOL.md` §3 and writes the Ansible
inventory that `../ansible/` consumes. Nothing here installs software; that is
Ansible's job.

| Name | Role | Type | vCPU / RAM / disk | Private IP |
| --- | --- | --- | --- | --- |
| n01 … n12 | Cassandra | cx22 | 2 / 4 GB / 40 GB | 10.0.1.11 … 10.0.1.22 |
| c0 | controller | cx22 | 2 / 4 GB / 40 GB | 10.0.1.10 |
| w0 | workload | cpx21 | 3 / 4 GB / 80 GB | 10.0.1.30 |

All Ubuntu 24.04, one private network `10.0.0.0/16` with subnet `10.0.1.0/24`,
one firewall (SSH + ICMP from anywhere, everything from the private range).
Public IPv4 only (IPv6 disabled to keep Ansible/chrony addressing simple).

## Usage

```bash
cd infra/terraform
export TF_VAR_hcloud_token='<Hetzner Cloud API token, read/write>'
cp terraform.tfvars.example terraform.tfvars    # edit ssh_public_key_path / location
terraform init
terraform plan
terraform apply
# -> writes ../ansible/inventory.ini, prints public IPs
```

`terraform destroy` removes everything (including the data on the VMs — run
`ansible-playbook collect.yml` first).

Provider versions are pinned with `~>` in `versions.tf`; `terraform init`
writes `.terraform.lock.hcl`, commit it to pin exact versions.

## Cost estimate (Hetzner list prices, EU locations, 2025; verify on hetzner.com/cloud)

| Item | Qty | €/month each | €/month | €/hour |
| --- | --- | --- | --- | --- |
| cx22 (incl. primary IPv4) | 13 | ≈ 3.79 | ≈ 49.3 | ≈ 0.079 |
| cpx21 (incl. primary IPv4) | 1 | ≈ 5.35 | ≈ 5.4 | ≈ 0.009 |
| Private network, firewall | — | 0 | 0 | 0 |
| **Total** | 14 | | **≈ 55 €/month** | **≈ 0.09 €/hour** |

Billing is hourly, capped at the monthly price. One 6-hour campaign ≈ 0.55 €;
the three-week schedule of PROTOCOL.md §9 with the cluster left running ≈ 40 €;
provisioning only for the ~8 campaign/smoke-test days ≈ 20 €. 20 TB outbound
traffic per server is included, so trace collection is free.

Note: Hetzner periodically renames the shared-vCPU line (cx22 → cx23 etc.) and
some types are not orderable in every location. If `apply` fails with an
unknown or unavailable server type, run `hcloud server-type list` and set
`cassandra_server_type` / `controller_server_type` / `workload_server_type`
in `terraform.tfvars`. Any 2 vCPU / 4 GB type is fine for the protocol.

## Swapping the provider

The Ansible playbooks only need an inventory with groups `[cassandra]`,
`[controller]`, `[workload]`, an `ansible_host` per host and the fixed
private IPs (already in `../ansible/host_vars/`). Any provider that gives you
Ubuntu 24.04 hosts on one private L2/L3 segment works:

* **AWS**: `aws.tf.example` is a commented, self-contained sketch with
  `t3.medium` instances, one VPC subnet with the same fixed private IPs, and
  the same `inventory.tftpl`. Copy it to its own root module, uncomment, and
  set `ansible_user = "ubuntu"` (the inventory picks that up). Expect ≈ 8× the
  Hetzner cost.
* **Anything else / bare metal**: write `../ansible/inventory.ini` by hand
  following `../ansible/inventory.ini.example` and keep the private IPs.

The only provider-specific assumptions in Ansible are: cgroup v2 (Ubuntu ≥ 22.04
default), a kernel with `dm-delay` and PSI (`/proc/pressure`, Ubuntu default),
and that the private IP in `host_vars` is bound to some interface on the host.
