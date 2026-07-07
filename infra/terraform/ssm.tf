resource "aws_ssm_parameter" "db_password" {
  name        = "/${var.project}/db_password"
  description = "TimescaleDB password, fetched by the EC2 instance's user-data at boot"
  type        = "SecureString"
  value       = var.db_password
}
