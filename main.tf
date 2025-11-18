########### Role Creation ##############
resource "aws_iam_role" "transcribe_lambda_role" {
  name = "bll-${var.env}-banking_ai_TranscribeLambdaRole"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role" "summarize_lambda_role" {
  name = "banking_ai_SummarizeLambdaRole"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

########### Policy Creation ##############
resource "aws_iam_policy" "s3_policy" {
  name        = "bll-${var.env}-banking_ai_S3Policy"
  description = "Policy to allow S3 operations"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:DeleteObject"
        ]
        Resource = ["${aws_s3_bucket.source_bucket.arn}/*"]
      }
    ]
  })
}

resource "aws_iam_policy" "transcribe_policy" {
  name        = "bll-${var.env}-banking_ai_TranscribePolicy"
  description = "Policy to allow transcribe operations"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "transcribe:StartTranscriptionJob",
          "ec2:DescribeNetworkInterfaces",
          "ec2:CreateNetworkInterface",
          "ec2:DeleteNetworkInterface",
          "ec2:DescribeInstances",
          "ec2:AttachNetworkInterface"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_policy" "bedrock_policy" {
  name        = "bll-${var.env}-banking_ai_BedrockPolicy"
  description = "Policy to allow Bedrock operations"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_policy" "summarize_transcribe_policy" {
  name        = "bll-${var.env}-banking_ai_SummarizeTranscribePolicy"
  description = "Policy to allow Transcribe operations"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "transcribe:GetTranscriptionJob",
          "transcribe:DeleteTranscriptionJob",
          "ec2:DescribeNetworkInterfaces",
          "ec2:CreateNetworkInterface",
          "ec2:DeleteNetworkInterface",
          "ec2:DescribeInstances",
          "ec2:AttachNetworkInterface"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_policy" "summarize_s3_policy" {
  name        = "bll-${var.env}-banking_ai_SummarizeS3Policy"
  description = "Policy to allow S3 operations"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject"
        ]
        Resource = "*"
      }
    ]
  })
}

########### Policy Attachment ##############
resource "aws_iam_role_policy_attachment" "lambda_basic_execution_policy_transcribe" {
  role       = aws_iam_role.transcribe_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "transcribe_policy_attach" {
  role       = aws_iam_role.transcribe_lambda_role.name
  policy_arn = aws_iam_policy.transcribe_policy.arn
}

resource "aws_iam_role_policy_attachment" "s3_policy_attach_transcribe" {
  role       = aws_iam_role.transcribe_lambda_role.name
  policy_arn = aws_iam_policy.s3_policy.arn
}

resource "aws_iam_role_policy_attachment" "lambda_basic_execution_policy_summarize" {
  role       = aws_iam_role.summarize_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "bedrock_policy_attach" {
  role       = aws_iam_role.summarize_lambda_role.name
  policy_arn = aws_iam_policy.bedrock_policy.arn
}

resource "aws_iam_role_policy_attachment" "summarize_transcribe_policy_attach" {
  role       = aws_iam_role.summarize_lambda_role.name
  policy_arn = aws_iam_policy.summarize_transcribe_policy.arn
}

resource "aws_iam_role_policy_attachment" "summarize_s3_policy_attach" {
  role       = aws_iam_role.summarize_lambda_role.name
  policy_arn = aws_iam_policy.summarize_s3_policy.arn
}

################ Main Bucket creation #########
resource "aws_s3_bucket" "source_bucket" {
  bucket        = "bll-${var.env}-banking-ai-core-bucket-${var.region}"
  force_destroy = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "eks_bukcket_encryption" {
  bucket = aws_s3_bucket.source_bucket.bucket
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "versioning_examplbucket_versioning" {
  bucket = aws_s3_bucket.source_bucket.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "s3_eks_bucket_access_block" {
  bucket                  = aws_s3_bucket.source_bucket.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

########### Upload ConfigFiles to bucket ##############
resource "aws_s3_object" "dist" {
  for_each      = fileset("${path.module}/Uploadfiles", "*")
  bucket        = aws_s3_bucket.source_bucket.id
  key           = "ConfigFiles/${each.value}"
  source        = "${path.module}/Uploadfiles/${each.value}"
  source_hash   = filemd5("${path.module}/Uploadfiles/${each.value}")
  #acl         = "private" # Optional: Set the access level
}

# Create Banking folder structure
resource "aws_s3_object" "banking_recordings" {
  bucket = aws_s3_bucket.source_bucket.id
  key    = "Banking/recordings/"
  source = "/dev/null"
}

resource "aws_s3_object" "banking_transcription" {
  bucket = aws_s3_bucket.source_bucket.id
  key    = "Banking/transcription/"
  source = "/dev/null"
}

resource "aws_s3_object" "banking_summary" {
  bucket = aws_s3_bucket.source_bucket.id
  key    = "Banking/Summary/"
  source = "/dev/null"
}

########### Transcribe Lambda Creation ##############
resource "aws_lambda_function" "transcribe_function" {
  function_name = "bll-${var.env}-banking_ai_transcribe"
  role          = aws_iam_role.transcribe_lambda_role.arn
  handler       = "lambda-transcribe.lambda_handler"
  runtime       = "python3.11"
  memory_size   = 128
  timeout       = 90

  layers = [aws_lambda_layer_version.lambda_layer.arn]

  environment {
    variables = {
      AUDIO_LANGUAGE = "he-IL"
    }
  }

  # vpc_config {
  #   subnet_ids         = data.aws_subnets.ai.ids
  #   security_group_ids = [aws_security_group.ai.id]
  # }

  filename         = "./lambda-transcribe.py.zip"
  source_code_hash = filebase64sha256("./lambda-transcribe.py.zip")
}

########### Summarize Lambda Creation ##############
resource "aws_lambda_function" "summarize_function" {
  function_name = "bll-${var.env}-banking_ai_summarize"
  role          = aws_iam_role.summarize_lambda_role.arn
  handler       = "lambda-summarize.lambda_handler"
  runtime       = "python3.11"
  memory_size   = 128
  timeout       = 240

  environment {
    variables = {
      MODEL_ID       = "anthropic.claude-3-haiku-20240307-v1:0"
      MODEL_ID_1     = "us.anthropic.claude-3-5-haiku-20241022-v1:0"
      MODEL_ID_2     = "anthropic.claude-3-5-sonnet-20240620-v1:0"
      STEPS_LANGUAGE = "Hebrew"
    }
  }

  # vpc_config {
  #   subnet_ids         = data.aws_subnets.ai.ids
  #   security_group_ids = [aws_security_group.ai.id]
  # }

  filename         = "./lambda-summarize.py.zip"
  source_code_hash = filebase64sha256("./lambda-summarize.py.zip")
}

################# Lambda Layer ##############
resource "aws_lambda_layer_version" "lambda_layer" {
  filename   = "./ffmpeg.zip"
  layer_name = "ffmpeg"

  compatible_runtimes = ["python3.11"]
}

########### S3 Lambda Permissions ##############
resource "aws_lambda_permission" "allow_s3" {
  statement_id  = "AllowS3InvokeTranscribe"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.transcribe_function.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.source_bucket.arn
}

resource "aws_lambda_permission" "allow_s3_summarize" {
  statement_id  = "AllowS3InvokeSummarize"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.summarize_function.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.source_bucket.arn
}

########### S3 event Creation (single notification resource) ##############
resource "aws_s3_bucket_notification" "banking_notifications" {
  bucket = aws_s3_bucket.source_bucket.id

  # Transcribe Lambda – audio files in Banking/recordings/
  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".mp3"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".MP3"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".wav"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".WAV"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".m4a"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".M4A"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".mp4"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.transcribe_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".MP4"
  }

  # Summarize Lambda – txt/json in Banking/recordings/
  lambda_function {
    lambda_function_arn = aws_lambda_function.summarize_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".txt"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.summarize_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".TXT"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.summarize_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".json"
  }

  lambda_function {
    lambda_function_arn = aws_lambda_function.summarize_function.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "Banking/recordings/"
    filter_suffix       = ".JSON"
  }

  # Ensure permissions exist before S3 tries to validate destinations
  depends_on = [
    aws_lambda_permission.allow_s3,
    aws_lambda_permission.allow_s3_summarize
  ]
}

########### Event bridge Creation ##############
# Triggers summarize_function lambda when transcription job is completed
resource "aws_cloudwatch_event_rule" "transcribe_event" {
  name        = "bll-${var.env}-banking_ai_transcribeEventForSummarizationLambda"
  description = "Completed Transcription Jobs"
  event_pattern = jsonencode({
    source = ["aws.transcribe"]
    detail = {
      TranscriptionJobStatus = ["COMPLETED"]
    }
  })
}

resource "aws_cloudwatch_event_target" "transcribe_event_target" {
  rule      = aws_cloudwatch_event_rule.transcribe_event.name
  target_id = "lambda_target"
  arn       = aws_lambda_function.summarize_function.arn
}

resource "aws_lambda_permission" "allow_cloudwatch" {
  statement_id  = "AllowCloudWatchInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.summarize_function.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.transcribe_event.arn
}
