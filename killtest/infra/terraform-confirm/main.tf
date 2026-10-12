# SIG-φ confirmatory test (amendment A10, section 7): 8 droplets, one arm of six dedicated Cassandra nodes.
#
# Copied from ../terraform-killtest and kept standalone: its own VPC, firewall, project and state, so it never touches
# the kill test's state or files. It writes ../ansible/confirm-inventory.ini, ../../config/hosts-confirm.json and
# ../ssh_config_confirm (not the kill test's ../ssh_config).
#
# Apply only with the user's go (killtest/CLAUDE_CONFIRM.md section 2). Claude may run `plan` without -out; a saved
# plan holds the token, so the user plans to a file and applies that file:
#   terraform -chdir=infra/terraform-confirm plan -var-file=confirm.tfvars -out=confirm.plan
#   terraform -chdir=infra/terraform-confirm apply confirm.plan          (then delete confirm.plan)

terraform {
  required_version = ">= 1.6"
  required_providers {
    digitalocean = { source = "digitalocean/digitalocean", version = "~> 2.40" }
    local        = { source = "hashicorp/local", version = "~> 2.5" }
  }
}

provider "digitalocean" {
  token = var.do_token
}

locals {
  droplets = merge(
    { for n in var.nodes : n => { size = var.node_size, role = "cassandra", arm = "dedicated" } },
    { (var.loadgen) = { size = var.loadgen_size, role = "loadgen", arm = "dedicated" } },
    { (var.controller) = { size = var.controller_size, role = "controller", arm = "" } },
  )
  # A10 section 7's list prices (USD per hour); checked against DigitalOcean's pricing page at provisioning
  price = { "c2-2vcpu-4gb" = 0.0700, "s-4vcpu-8gb" = 0.0714, "c-4" = 0.125, "s-1vcpu-2gb" = 0.0179 }
}

resource "digitalocean_vpc" "kt" {
  name     = "sigphi-confirm-${var.region}"
  region   = var.region
  ip_range = var.vpc_cidr
}

data "digitalocean_ssh_key" "me" {
  count = var.ssh_key_fingerprint == null ? 1 : 0
  name  = var.ssh_key_name
}

resource "digitalocean_droplet" "node" {
  for_each   = local.droplets
  name       = each.key
  region     = var.region
  size       = each.value.size
  image      = var.image
  vpc_uuid   = digitalocean_vpc.kt.id
  ssh_keys   = [var.ssh_key_fingerprint != null ? var.ssh_key_fingerprint : data.digitalocean_ssh_key.me[0].id]
  monitoring = false
  tags       = ["sigphi-confirm", "kt-${each.value.role}", each.value.arm == "" ? "kt-control" : "kt-${each.value.arm}"]
}

resource "digitalocean_firewall" "kt" {
  name        = "sigphi-confirm"
  droplet_ids = [for d in digitalocean_droplet.node : d.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = var.ssh_allow_cidrs
  }
  inbound_rule {
    protocol         = "icmp"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }
  # everything inside the VPC: Cassandra 7000/9042/7199, Jolokia 8778 (localhost only anyway), collector 9115, chrony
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

resource "digitalocean_project" "kt" {
  name        = "sigphi-confirm"
  description = "SIG-phi confirmatory test, amendment A10 (destroy after the fault day)"
  purpose     = "Research"
  environment = "Development"
  resources   = [for d in digitalocean_droplet.node : d.urn]
}

resource "local_file" "inventory" {
  filename = "${path.module}/../ansible/confirm-inventory.ini"
  content = templatefile("${path.module}/inventory.tftpl", {
    nodes = { for k, d in digitalocean_droplet.node : k => {
      public  = d.ipv4_address
      private = d.ipv4_address_private
      role    = local.droplets[k].role
      arm     = local.droplets[k].arm
    } }
    cassandra_nodes = var.nodes
    ssh_user        = var.ssh_user
    ansible_user    = var.ansible_user
    vpc_cidr        = var.vpc_cidr
  })
}

resource "local_file" "hosts_json" {
  filename = "${path.module}/../../config/hosts-confirm.json"
  content  = jsonencode({ for k, d in digitalocean_droplet.node : k => d.ipv4_address_private })
}

resource "local_file" "ssh_config" {
  filename        = "${path.module}/../ssh_config_confirm"
  file_permission = "0644"
  content = templatefile("${path.module}/ssh_config.tftpl", {
    hosts = { for k, d in digitalocean_droplet.node : k => d.ipv4_address }
    user  = var.ssh_user
  })
}
