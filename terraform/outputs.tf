output "api_gateway_url" {
  value       = aws_api_gateway_stage.stage.invoke_url
  description = "The base URL of the Cost Optimizer REST API."
}

output "recommendations_endpoint" {
  value       = "${aws_api_gateway_stage.stage.invoke_url}/recommendations"
  description = "GET endpoint to retrieve scanning recommendations."
}

output "optimize_endpoint" {
  value       = "${aws_api_gateway_stage.stage.invoke_url}/optimize"
  description = "POST endpoint to execute remediation actions."
}

output "lambda_arn" {
  value       = aws_lambda_function.cost_optimizer_lambda.arn
  description = "The ARN of the Cost Optimizer scanner Lambda."
}

output "curl_recommendations_example" {
  value       = "curl -i -X GET ${aws_api_gateway_stage.stage.invoke_url}/recommendations"
  description = "Quick curl example command to retrieve cost recommendations."
}

output "curl_optimize_dry_run_example" {
  value       = "curl -i -X POST ${aws_api_gateway_stage.stage.invoke_url}/optimize -H \"Content-Type: application/json\" -d '{\"resource_id\": \"i-0fc9b04f3261a86bc\", \"action\": \"stop_instance\", \"dry_run\": true}'"
  description = "Quick curl example command to run a dry-run optimization action."
}
