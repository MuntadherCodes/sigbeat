output "public_ips" {
  description = "Public IPv4 address of every server, by name."
  value       = { for name, srv in hcloud_server.node : name => srv.ipv4_address }
}

output "private_ips" {
  description = "Fixed private IP of every server, by name (matches infra/ansible/host_vars)."
  value       = { for name, srv in local.servers : name => srv.ip }
}

output "cassandra_nodes" {
  description = "Ordered list of Cassandra node names."
  value       = sort(keys(local.cassandra_nodes))
}

output "inventory_file" {
  description = "Path of the generated Ansible inventory."
  value       = local_file.inventory.filename
}

output "ssh_controller" {
  description = "SSH command for the controller."
  value       = "ssh ${var.ansible_user}@${hcloud_server.node["c0"].ipv4_address}"
}
