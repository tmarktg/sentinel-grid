output "instance_id" {
  description = "EC2 instance ID -- use with `aws ssm start-session --target <id>` for shell access"
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "Elastic IP -- stable across instance stop/start"
  value       = aws_eip.app.public_ip
}

output "dashboard_url" {
  value = "http://${aws_eip.app.public_ip}"
}

output "api_url" {
  value = "http://${aws_eip.app.public_ip}:8000"
}

output "ingestion_url" {
  value = "http://${aws_eip.app.public_ip}:8001"
}

output "ecr_repository_urls" {
  value = { for name, repo in aws_ecr_repository.service : name => repo.repository_url }
}

output "github_actions_role_arn" {
  description = "Set as the AWS_ROLE_ARN GitHub Actions secret for the build/deploy workflow"
  value       = aws_iam_role.github_actions_deploy.arn
}
