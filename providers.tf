####################################
### Configure the AWS Provider #####
####################################

provider "aws" {
  #region = "eu-west-1"
  region = "${var.region}"
  ##### Default tags for aws discounts and Project name ###########
  default_tags {
    tags = {
      Environment = "sandbox"
      Project     = "Project-AI-transcription"
    }
  }
}



################################################
#### Definition of backend state for IAC #######
################################################

##### The S3 bucket has been created in advanced in S3 Section###########

 terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.30.0"
    }
  }
  backend "s3" {
    bucket = "backend-ai-callsummary-sbx"
    key    = "global/s3/terraform.tfstate"
    region = "eu-west-1"
  }
} 