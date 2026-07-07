variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Short name used to prefix/tag resources"
  type        = string
  default     = "sentinel-grid"
}

variable "instance_type" {
  description = "EC2 instance type -- t3.micro is free-tier eligible"
  type        = string
  default     = "t3.micro"
}

variable "db_password" {
  description = "TimescaleDB password, stored as an SSM SecureString -- never committed. Provide via TF_VAR_db_password or a .tfvars file (gitignored)."
  type        = string
  sensitive   = true
}

variable "allowed_http_cidr" {
  description = "CIDR allowed to reach the frontend/API/ingestion ports. Defaults to open (0.0.0.0/0) since this is a public-facing demo dashboard; narrow it for anything more sensitive."
  type        = string
  default     = "0.0.0.0/0"
}

variable "github_repo" {
  description = "GitHub \"owner/repo\" allowed to assume the CI deploy role via OIDC -- no long-lived AWS keys in GitHub secrets"
  type        = string
  default     = "tmarktg/sentinel-grid"
}
