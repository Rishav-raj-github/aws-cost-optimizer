variable "aws_region" {
  type        = string
  description = "The target AWS Region for resource deployment and scanning."
  default     = "us-east-1"
}

variable "environment" {
  type        = string
  description = "Resource lifecycle stage (e.g., dev, staging, prod)."
  default     = "prod"
}

variable "resource_prefix" {
  type        = string
  description = "Prefix prepended to all created resources for identification."
  default     = "aws-cost-optimizer"
}

variable "mock_mode" {
  type        = bool
  description = "If true, the Lambda runs in simulation mode returning high-fidelity mock data without making real API calls to AWS billing."
  default     = true
}
