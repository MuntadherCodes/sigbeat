output "public_ips" {
  value = { for k, d in digitalocean_droplet.node : k => d.ipv4_address }
}

output "private_ips" {
  value = { for k, d in digitalocean_droplet.node : k => d.ipv4_address_private }
}

output "droplets" {
  description = "Name, size and list price per hour"
  value       = { for k, v in local.droplets : k => { size = v.size, usd_per_hour = lookup(local.price, v.size, null) } }
}

output "hourly_cost_usd" {
  description = "Sum of the droplets' list prices (A10 section 7: 0.509; with w1 on c-4 about 0.563)"
  value       = sum([for k, v in local.droplets : lookup(local.price, v.size, 0)])
}
