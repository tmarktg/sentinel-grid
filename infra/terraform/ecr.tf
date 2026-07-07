locals {
  ecr_services = ["ingestion", "api", "analytics", "frontend", "notifier"]
}

resource "aws_ecr_repository" "service" {
  for_each = toset(local.ecr_services)

  name                 = "${var.project}/${each.value}"
  image_tag_mutability = "MUTABLE"

  # Lets `terraform destroy` remove a repo that still has images pushed to
  # it (the default otherwise refuses to delete a non-empty repository).
  # Fine for this project: images are rebuilt from source on every deploy,
  # never the only copy of anything.
  force_delete = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "service" {
  for_each = aws_ecr_repository.service

  repository = each.value.name
  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "keep last 10 images"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 10
        }
        action = { type = "expire" }
      }
    ]
  })
}
