output "public_ips" {
  value = { for k, d in digitalocean_droplet.node : k => d.ipv4_address }
}

output "private_ips" {
  value = { for k, d in digitalocean_droplet.node : k => d.ipv4_address_private }
}

output "hourly_cost_usd" {
  description = "Sum of the droplets' list prices (check against the DigitalOcean pricing page)"
  value       = "about 0.478 per hour for the default sizes (s-2vcpu-4gb x3, c2-2vcpu-4gb x3, s-4vcpu-8gb x2, s-1vcpu-2gb)"
}
