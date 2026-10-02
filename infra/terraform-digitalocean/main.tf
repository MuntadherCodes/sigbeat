# SIG-phi testbed on DigitalOcean (PROTOCOL.md section 3):
#   n01..n12  Cassandra nodes   s-2vcpu-4gb
#   c0        controller        s-2vcpu-4gb
#   w0        workload          s-4vcpu-8gb
# One VPC, one cloud firewall (SSH + ICMP from anywhere, everything inside the VPC).
#
# DigitalOcean assigns VPC addresses itself, so unlike the Hetzner variant the private IPs are
# not fixed up front: after `apply` Terraform writes both ../ansible/inventory.ini and
# ../ansible/host_vars/<name>.yml with the addresses that were actually assigned. Nothing in the
# Ansible playbooks assumes the .10/.11../.30 numbering; everything derives from host_vars.

locals {
  cassandra_nodes = {
    for i in range(1, var.cassandra_node_count + 1) :
    format("n%02d", i) => { size = var.cassandra_size, role = "cassandra" }
  }

  droplets = merge(local.cassandra_nodes, {
    c0 = { size = var.controller_size, role = "controller" }
    w0 = { size = var.workload_size, role = "workload" }
  })

  ssh_public_key = var.ssh_public_key != "" ? var.ssh_public_key : file(pathexpand(var.ssh_public_key_path))
}

resource "digitalocean_ssh_key" "default" {
  name       = "${var.name_prefix}-key"
  public_key = local.ssh_public_key
}

resource "digitalocean_vpc" "private" {
  name     = "${var.name_prefix}-vpc"
  region   = var.region
  ip_range = var.vpc_cidr
}

resource "digitalocean_droplet" "node" {
  for_each = local.droplets

  name       = each.key
  region     = var.region
  size       = each.value.size
  image      = var.image
  vpc_uuid   = digitalocean_vpc.private.id
  ssh_keys   = [digitalocean_ssh_key.default.fingerprint]
  ipv6       = false
  monitoring = false
  backups    = false
  tags       = [var.name_prefix, "${var.name_prefix}-${each.value.role}"]

  # cloud-init: nothing but hostname; Ansible does the rest.
  user_data = <<-CLOUDINIT
    #cloud-config
    hostname: ${each.key}
    preserve_hostname: false
    manage_etc_hosts: false
  CLOUDINIT

  lifecycle {
    ignore_changes = [user_data]
  }
}

# Firewall: SSH and ICMP from anywhere, everything between droplets of the project.
# DigitalOcean cloud firewalls filter VPC traffic too, so the intra-VPC rules are required
# (Cassandra 7000/7199/9042, chrony 123/udp, sigphi 9114, ssh from c0).
resource "digitalocean_firewall" "nodes" {
  name        = "${var.name_prefix}-fw"
  droplet_ids = [for d in digitalocean_droplet.node : d.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }
  inbound_rule {
    protocol         = "icmp"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }
  inbound_rule {
    protocol         = "tcp"
    port_range       = "1-65535"
    source_addresses = [var.vpc_cidr]
  }
  inbound_rule {
    protocol         = "udp"
    port_range       = "1-65535"
    source_addresses = [var.vpc_cidr]
  }
  inbound_rule {
    protocol         = "icmp"
    source_addresses = [var.vpc_cidr]
  }

  outbound_rule {
    protocol              = "tcp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
  outbound_rule {
    protocol              = "udp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
  outbound_rule {
    protocol              = "icmp"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}

resource "digitalocean_project" "sigphi" {
  name        = var.name_prefix
  purpose     = "Other"
  environment = "Development"
  description = "SIG-phi fail-slow failure detector evaluation testbed"
  resources   = [for d in digitalocean_droplet.node : d.urn]
}

# ---- Ansible inventory and host_vars from the assigned addresses ----------------------

locals {
  hosts = {
    for name, d in digitalocean_droplet.node : name => {
      role       = local.droplets[name].role
      public_ip  = d.ipv4_address
      private_ip = d.ipv4_address_private
    }
  }
}

resource "local_file" "inventory" {
  filename        = "${path.module}/${var.ansible_dir}/inventory.ini"
  file_permission = "0644"
  content = templatefile("${path.module}/../terraform/inventory.tftpl", {
    hosts        = local.hosts
    ansible_user = var.ansible_user
  })
}

resource "local_file" "host_vars" {
  for_each        = local.hosts
  filename        = "${path.module}/${var.ansible_dir}/host_vars/${each.key}.yml"
  file_permission = "0644"
  content         = <<-YML
    # Written by infra/terraform-digitalocean (assigned by the DigitalOcean VPC) -- do not edit by hand.
    private_ip: ${each.value.private_ip}
  YML
}
