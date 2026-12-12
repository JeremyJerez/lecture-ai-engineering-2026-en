variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "us-east-1"
}

variable "allowed_account_ids" {
  description = "AWS account IDs allowed for this deployment. null removes the restriction."
  type        = list(string)
  default     = null
}

variable "allowed_emails" {
  description = "Email addresses allowed to sign in. Other addresses cannot sign up or sign in."
  type        = list(string)

  validation {
    condition     = length(var.allowed_emails) > 0
    error_message = "Specify at least one sign-in email in allowed_emails."
  }

  validation {
    condition     = alltrue([for e in var.allowed_emails : can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", e))])
    error_message = "Enter a valid email address in allowed_emails (for example, name@example.ac.jp)."
  }

  validation {
    condition     = alltrue([for e in var.allowed_emails : !endswith(lower(e), "@example.com")])
    error_message = "Replace the example address (@example.com) in allowed_emails with your own address."
  }

  validation {
    condition     = length(distinct([for e in var.allowed_emails : lower(e)])) == length(var.allowed_emails)
    error_message = "Remove the duplicate email addresses from allowed_emails."
  }
}

variable "project_name" {
  description = "Project name used for resource name prefixes and tags (lowercase ASCII letters, digits and hyphens)"
  type        = string
  default     = "simplechat"

  validation {
    condition     = can(regex("^[a-z0-9-]{3,20}$", var.project_name))
    error_message = "Use 3 to 20 lowercase letters, digits or hyphens for project_name."
  }
}

variable "model_id" {
  description = "Model invoked by Lambda: a Bedrock model ID (inference profile ID), or a Gemini model name when llm_provider = \"gemini\""
  type        = string
  default     = "us.amazon.nova-lite-v1:0"
}

# ---------- Lecture 07 Advanced 1: switch the LLM endpoint ----------
variable "llm_provider" {
  description = "LLM provider called by the Lambda: \"bedrock\" (default) or \"gemini\""
  type        = string
  default     = "bedrock"

  validation {
    condition     = contains(["bedrock", "gemini"], var.llm_provider)
    error_message = "llm_provider must be \"bedrock\" or \"gemini\"."
  }
}

variable "gemini_secret_name" {
  description = "Secrets Manager secret that holds the Gemini API key. Create it with the AWS CLI, not Terraform, so the key never enters state"
  type        = string
  default     = "simplechat/gemini-api-key"
}

variable "max_output_tokens" {
  description = "Maximum output tokens per answer (Bedrock maxTokens / Gemini maxOutputTokens)"
  type        = number
  default     = 512

  validation {
    condition     = var.max_output_tokens >= 1 && var.max_output_tokens <= 8192 && floor(var.max_output_tokens) == var.max_output_tokens
    error_message = "max_output_tokens must be a whole number from 1 to 8192."
  }
}

# ---------- Lecture 07 Advanced 2: Blue/Green with a Lambda alias ----------
variable "enable_blue_green" {
  description = "Publish Lambda versions and route API Gateway through the live alias. false keeps the original deployment"
  type        = bool
  default     = false
}

variable "stable_version" {
  description = "Primary version (Blue) for the live alias. A null value uses the latest version."
  type        = string
  default     = null
}

variable "canary_weight" {
  description = "Fraction routed to the latest version (Green), from 0 inclusive to 1 exclusive."
  type        = number
  default     = 0

  validation {
    condition     = var.canary_weight >= 0 && var.canary_weight < 1
    error_message = "canary_weight must be greater than or equal to 0 and less than 1."
  }

  validation {
    condition     = var.canary_weight == 0 || var.enable_blue_green
    error_message = "Set enable_blue_green = true before using canary_weight."
  }
}

# Temporary for Lecture 07. Do not use for the final project.
# The shared role is removed after the homework deadline.
variable "shared_bedrock_role_arn" {
  description = "Shared Bedrock role Lambda uses when Bedrock is unavailable in this account (empty disables it)"
  type        = string
  default     = "arn:aws:iam::801829805030:role/simplechat-shared-bedrock"
}

variable "lambda_timeout_seconds" {
  description = "Chat Lambda timeout in seconds"
  type        = number
  default     = 30
}

variable "log_retention_days" {
  description = "Retention period of the Lambda logs in CloudWatch Logs, in days"
  type        = number
  default     = 7
}
