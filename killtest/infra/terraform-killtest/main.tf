# SIG-φ kill test: 9 droplets in two arms (kill-test plan, "Testbed and cost").
#
# Standalone on purpose (option b of the day-0 review): the campaign's infra/terraform-digitalocean module has one size
# for every Cassandra node and fixed names, and would overwrite the campaign's inventory. This configuration has its
# own VPC, firewall and project, and writes ../ansible/killtest-inventory.ini and ../../config/hosts.json. It never
# touches the campaign's state.
#
# Apply only with the user's yes (killtest/CLAUDE_KILLTEST.md rule 1). The repository's .claude/settings.json denies
# "terraform apply" to Claude, so the user runs it: plan to a file, then apply that file.
#   terraform -chdir=infra/terraform-killtest plan -var-file=killtest.tfvars -out=kt.plan
#   terraform -chdir=infra/terraform-killtest apply kt.plan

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
    { for n in var.shared_nodes : n => { size = var.shared_size, role = "cassandra", arm = "shared" } },
    { for n in var.dedicated_nodes : n => { size = var.dedicated_size, role = "cassandra", arm = "dedicated" } },
    { (var.loadgen_shared) = { size = var.loadgen_size, role = "loadgen", arm = "shared" } },
    { (var.loadgen_dedicated) = { size = var.loadgen_size, role = "loadgen", arm = "dedicated" } },
    { (var.controller) = { size = var.controller_size, role = "controller", arm = "" } },
  )
}

resource "digitalocean_vpc" "kt" {
  name     = "sigphi-killtest-${var.region}"
  region   = var.region
  ip_range = var.vpc_cidr
}

data "digitalocean_ssh_key" "me" {
  name = var.ssh_key_name
}

resource "digitalocean_droplet" "node" {
  for_each   = local.droplets
  name       = each.key
  region     = var.region
  size       = each.value.size
  image      = var.image
  vpc_uuid   = digitalocean_vpc.kt.id
  ssh_keys   = [data.digitalocean_ssh_key.me.id]
  monitoring = false
  tags       = ["sigphi-killtest", "kt-${each.value.role}", each.value.arm == "" ? "kt-control" : "kt-${each.value.arm}"]
}

resource "digitalocean_firewall" "kt" {
  name        = "sigphi-killtest"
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
  name        = "sigphi-killtest"
  description = "SIG-phi kill test (destroy after the day-6 verdict)"
  purpose     = "Research"
  environment = "Development"
  resources   = [for d in digitalocean_droplet.node : d.urn]
}

resource "local_file" "inventory" {
  filename = "${path.module}/../ansible/killtest-inventory.ini"
  content = templatefile("${path.module}/inventory.tftpl", {
    nodes = { for k, d in digitalocean_droplet.node : k => {
      public  = d.ipv4_address
      private = d.ipv4_address_private
      role    = local.droplets[k].role
      arm     = local.droplets[k].arm
    } }
    shared_nodes    = var.shared_nodes
    dedicated_nodes = var.dedicated_nodes
    ssh_user        = var.ssh_user
    ansible_user    = var.ansible_user
    vpc_cidr        = var.vpc_cidr
  })
}

resource "local_file" "hosts_json" {
  filename = "${path.module}/../../config/hosts.json"
  content  = jsonencode({ for k, d in digitalocean_droplet.node : k => d.ipv4_address_private })
}

resource "local_file" "ssh_config" {
  filename        = "${path.module}/../ssh_config"
  file_permission = "0644"
  content = templatefile("${path.module}/ssh_config.tftpl", {
    hosts = { for k, d in digitalocean_droplet.node : k => d.ipv4_address }
    user  = var.ssh_user
  })
}
