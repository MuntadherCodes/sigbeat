# SIG-phi testbed on Hetzner Cloud (PROTOCOL.md section 3):
#   n01..n12  Cassandra nodes   cx22   10.0.1.11 .. 10.0.1.22
#   c0        controller        cx22   10.0.1.10
#   w0        workload          cpx21  10.0.1.30
# One private network, one firewall (SSH from anywhere, everything inside the private net).

locals {
  cassandra_nodes = {
    for i in range(1, var.cassandra_node_count + 1) :
    format("n%02d", i) => {
      type = var.cassandra_server_type
      ip   = cidrhost(var.subnet_cidr, 10 + i)
      role = "cassandra"
    }
  }

  servers = merge(local.cassandra_nodes, {
    c0 = {
      type = var.controller_server_type
      ip   = cidrhost(var.subnet_cidr, 10)
      role = "controller"
    }
    w0 = {
      type = var.workload_server_type
      ip   = cidrhost(var.subnet_cidr, 30)
      role = "workload"
    }
  })

  ssh_public_key = var.ssh_public_key != "" ? var.ssh_public_key : file(pathexpand(var.ssh_public_key_path))
}

resource "hcloud_ssh_key" "default" {
  name       = "${var.name_prefix}-key"
  public_key = local.ssh_public_key
}

resource "hcloud_network" "private" {
  name     = "${var.name_prefix}-net"
  ip_range = var.network_cidr
  labels = {
    project = var.name_prefix
  }
}

resource "hcloud_network_subnet" "private" {
  network_id   = hcloud_network.private.id
  type         = "cloud"
  network_zone = var.network_zone
  ip_range     = var.subnet_cidr
}

# Hetzner Cloud firewalls only filter the public interface; traffic on the
# private network is never filtered. The private-net rules below are therefore
# a statement of intent (and matter if a server is ever attached to a public
# subnet). Outbound traffic is unrestricted because no "out" rules are defined.
resource "hcloud_firewall" "nodes" {
  name = "${var.name_prefix}-fw"
  labels = {
    project = var.name_prefix
  }

  rule {
    description = "SSH from anywhere"
    direction   = "in"
    protocol    = "tcp"
    port        = "22"
    source_ips  = ["0.0.0.0/0", "::/0"]
  }

  rule {
    description = "ICMP from anywhere (path MTU, ping)"
    direction   = "in"
    protocol    = "icmp"
    source_ips  = ["0.0.0.0/0", "::/0"]
  }

  rule {
    description = "All TCP inside the private network"
    direction   = "in"
    protocol    = "tcp"
    port        = "any"
    source_ips  = [var.network_cidr]
  }

  rule {
    description = "All UDP inside the private network"
    direction   = "in"
    protocol    = "udp"
    port        = "any"
    source_ips  = [var.network_cidr]
  }
}

resource "hcloud_server" "node" {
  for_each = local.servers

  name        = each.key
  server_type = each.value.type
  image       = var.image
  location    = var.location

  ssh_keys     = [hcloud_ssh_key.default.id]
  firewall_ids = [hcloud_firewall.nodes.id]

  labels = {
    project = var.name_prefix
    role    = each.value.role
  }

  public_net {
    ipv4_enabled = true
    ipv6_enabled = false
  }

  network {
    network_id = hcloud_network.private.id
    ip         = each.value.ip
  }

  # The subnet must exist before a server can be attached with a fixed IP.
  depends_on = [hcloud_network_subnet.private]
}

# Ansible inventory, regenerated on every apply.
resource "local_file" "inventory" {
  filename        = "${path.module}/${var.inventory_path}"
  file_permission = "0644"

  content = templatefile("${path.module}/inventory.tftpl", {
    ansible_user = var.ansible_user
    hosts = {
      for name, srv in hcloud_server.node :
      name => {
        public_ip  = srv.ipv4_address
        private_ip = local.servers[name].ip
        role       = local.servers[name].role
      }
    }
  })
}
