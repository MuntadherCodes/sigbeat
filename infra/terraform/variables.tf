variable "hcloud_token" {
  description = "Hetzner Cloud API token (project-scoped, read/write). Prefer `export TF_VAR_hcloud_token=...` over writing it into a tfvars file."
  type        = string
  sensitive   = true
}

variable "name_prefix" {
  description = "Prefix for project-level resources (network, firewall, SSH key). Server names stay n01..n12, c0, w0 because they double as hostnames and inventory names."
  type        = string
  default     = "sigphi"
}

variable "ssh_public_key_path" {
  description = "Path to the SSH public key that is installed as root on every server (used by Ansible)."
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_public_key" {
  description = "Inline SSH public key. If non-empty it takes precedence over ssh_public_key_path."
  type        = string
  default     = ""
}

variable "location" {
  description = "Hetzner location. All 14 servers must be in the same network zone as the private network (nbg1, fsn1 and hel1 are all eu-central)."
  type        = string
  default     = "nbg1"
}

variable "network_zone" {
  description = "Hetzner network zone of the private subnet; must match `location`."
  type        = string
  default     = "eu-central"
}

variable "image" {
  description = "OS image for every server."
  type        = string
  default     = "ubuntu-24.04"
}

variable "network_cidr" {
  description = "IP range of the private network (must contain subnet_cidr)."
  type        = string
  default     = "10.0.0.0/16"
}

variable "subnet_cidr" {
  description = "Private subnet all servers live in. Fixed IPs: c0 = .10, n01..n12 = .11 .. .22, w0 = .30."
  type        = string
  default     = "10.0.1.0/24"
}

variable "cassandra_node_count" {
  description = "Number of Cassandra nodes (n01..nNN). The protocol fixes this at 12."
  type        = number
  default     = 12
}

variable "cassandra_server_type" {
  description = "Server type for Cassandra nodes: 2 vCPU / 4 GB / 40 GB (PROTOCOL.md section 3). Check `hcloud server-type list` if cx22 is not orderable in your location."
  type        = string
  default     = "cx22"
}

variable "controller_server_type" {
  description = "Server type for the controller c0 (2 vCPU / 4 GB)."
  type        = string
  default     = "cx22"
}

variable "workload_server_type" {
  description = "Server type for the workload generator w0 (3 vCPU / 4 GB)."
  type        = string
  default     = "cpx21"
}

variable "ansible_user" {
  description = "SSH user written into the generated Ansible inventory. Hetzner Ubuntu images log in as root."
  type        = string
  default     = "root"
}

variable "inventory_path" {
  description = "Where the Ansible inventory is written (relative to this directory)."
  type        = string
  default     = "../ansible/inventory.ini"
}
