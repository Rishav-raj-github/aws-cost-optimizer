# Package the Lambda source code into a Zip archive automatically
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda"
  output_path = "${path.module}/cost_optimizer_payload.zip"
}

# AWS Lambda Function Resource
resource "aws_lambda_function" "cost_optimizer_lambda" {
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  function_name    = "${var.resource_prefix}-engine"
  role             = aws_iam_role.lambda_role.arn
  handler          = "cost_optimizer.lambda_handler"
  runtime          = "python3.10"
  timeout          = 300   # 5-minute timeout to allow thorough scans
  memory_size      = 256   # 256MB RAM for cost-effective scanning
  
  environment {
    variables = {
      MOCK_MODE          = var.mock_mode ? "true" : "false"
      AWS_DEFAULT_REGION = var.aws_region
    }
  }

  depends_on = [
    aws_iam_role_policy_attachment.lambda_policy_attach
  ]
}

# CloudWatch Log Group with automatic log expiration
resource "aws_cloudwatch_log_group" "lambda_log_group" {
  name              = "/aws/lambda/${aws_lambda_function.cost_optimizer_lambda.function_name}"
  retention_in_days = 14 # Keep logs for 14 days to prevent storage cost leakage
}
