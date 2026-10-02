variable "do_token" {
  description = "DigitalOcean personal access token with read/write scope. Prefer `export TF_VAR_do_token=...` over writing it into a tfvars file."
  type        = string
  sensitive   = true
}

variable "name_prefix" {
  description = "Prefix for project-level resources (VPC, firewall, SSH key, project). Droplet names stay n01..n12, c0, w0 because they double as hostnames and inventory names."
  type        = string
  default     = "sigphi"
}

variable "ssh_public_key_path" {
  description = "Path to the SSH public key installed as root on every droplet (used by Ansible)."
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_public_key" {
  description = "Inline SSH public key. If non-empty it takes precedence over ssh_public_key_path."
  type        = string
  default     = ""
}

variable "region" {
  description = "DigitalOcean region. All 14 droplets and the VPC live in one region (fra1, ams3, lon1, nyc3, sfo3, sgp1, blr1 ...)."
  type        = string
  default     = "fra1"
}

variable "image" {
  description = "Droplet image slug for every droplet."
  type        = string
  default     = "ubuntu-24-04-x64"
}

variable "vpc_cidr" {
  description = "IP range of the VPC (DigitalOcean allows /16 .. /24). Droplets get addresses assigned by DigitalOcean inside this range; Terraform writes the assigned addresses into the Ansible inventory and host_vars."
  type        = string
  default     = "10.0.1.0/24"
}

variable "cassandra_node_count" {
  description = "Number of Cassandra nodes (n01..nNN). The protocol fixes this at 12."
  type        = number
  default     = 12
}

variable "cassandra_size" {
  description = "Droplet size for Cassandra nodes: 2 vCPU / 4 GB / 80 GB SSD (PROTOCOL.md section 3)."
  type        = string
  default     = "s-2vcpu-4gb"
}

variable "controller_size" {
  description = "Droplet size for the controller c0."
  type        = string
  default     = "s-2vcpu-4gb"
}

variable "workload_size" {
  description = "Droplet size for the workload generator w0 (cassandra-stress wants a few cores)."
  type        = string
  default     = "s-4vcpu-8gb"
}

variable "ansible_user" {
  description = "SSH user written into the inventory. DigitalOcean Ubuntu images log in as root."
  type        = string
  default     = "root"
}

variable "ansible_dir" {
  description = "Path of the Ansible directory that receives inventory.ini and host_vars/*.yml."
  type        = string
  default     = "../ansible"
}
