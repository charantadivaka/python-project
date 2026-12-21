output "cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "api_task_definition_family" {
  value = aws_ecs_task_definition.api.family
}

output "service_names" {
  value = {
    frontend = aws_ecs_service.frontend.name
    api      = aws_ecs_service.api.name
    worker   = aws_ecs_service.worker.name
    beat     = aws_ecs_service.beat.name
  }
}
