# 1. Rest API Definition
resource "aws_api_gateway_rest_api" "api" {
  name        = "${var.resource_prefix}-api"
  description = "REST API gateway routing traffic to the AWS Cost Optimizer Lambda scanner."
  
  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

# 2. Proxy Resource (captures all sub-paths e.g., /recommendations, /optimize)
resource "aws_api_gateway_resource" "proxy" {
  rest_api_id = aws_api_gateway_rest_api.api.id
  parent_id   = aws_api_gateway_rest_api.api.root_resource_id
  path_part   = "{proxy+}"
}

# 3. ANY method on the proxy path (routes GET, POST, OPTIONS, etc.)
resource "aws_api_gateway_method" "proxy_any" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  resource_id   = aws_api_gateway_resource.proxy.id
  http_method   = "ANY"
  authorization = "NONE"
}

# 4. Lambda Integration for the proxy path
resource "aws_api_gateway_integration" "proxy_integration" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_resource.proxy.id
  http_method             = aws_api_gateway_method.proxy_any.http_method
  integration_http_method = "POST" # Lambda integration always executes via POST
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.cost_optimizer_lambda.invoke_arn
}

# 5. ANY method on the root path (so requests to the root '/' also route to Lambda if needed)
resource "aws_api_gateway_method" "root_any" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  resource_id   = aws_api_gateway_rest_api.api.root_resource_id
  http_method   = "ANY"
  authorization = "NONE"
}

# 6. Lambda Integration for the root path
resource "aws_api_gateway_integration" "root_integration" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_rest_api.api.root_resource_id
  http_method             = aws_api_gateway_method.root_any.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.cost_optimizer_lambda.invoke_arn
}

# 7. Gateway Deployment
resource "aws_api_gateway_deployment" "deployment" {
  depends_on = [
    aws_api_gateway_integration.proxy_integration,
    aws_api_gateway_integration.root_integration
  ]

  rest_api_id = aws_api_gateway_rest_api.api.id

  lifecycle {
    create_before_destroy = true
  }
}

# 8. Deployment Stage (Production environment)
resource "aws_api_gateway_stage" "stage" {
  deployment_id = aws_api_gateway_deployment.deployment.id
  rest_api_id   = aws_api_gateway_rest_api.api.id
  stage_name    = "prod"
}

# 9. Lambda Invoke Permission (allow API Gateway to trigger our Lambda)
resource "aws_lambda_permission" "apigw_permission" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.cost_optimizer_lambda.function_name
  principal     = "apigateway.amazonaws.com"

  # Access path scoping rule
  source_arn = "${aws_api_gateway_rest_api.api.execution_arn}/*/*"
}
