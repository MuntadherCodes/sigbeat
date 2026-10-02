output "public_ips" {
  description = "Public IPv4 per droplet (ssh root@<ip>)."
  value       = { for name, h in local.hosts : name => h.public_ip }
}

output "private_ips" {
  description = "VPC address per droplet, as assigned by DigitalOcean and written into Ansible host_vars."
  value       = { for name, h in local.hosts : name => h.private_ip }
}

output "cassandra_nodes" {
  value = sort([for name, h in local.hosts : name if h.role == "cassandra"])
}

output "inventory_file" {
  value = local_file.inventory.filename
}

output "ssh_controller" {
  description = "Ready-made ssh command for the controller."
  value       = "ssh ${var.ansible_user}@${local.hosts["c0"].public_ip}"
}
