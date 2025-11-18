# Banking AI - Sequential Prompt Processing System

## Overview

This system processes banking call recordings through AWS Transcribe and multiple sequential AI prompts using AWS Bedrock (Claude models). The system supports advanced features like prompt caching, output chaining, and multi-part JSON extraction.

## Features

- **Sequential Prompt Processing**: Multiple specialized prompts for comprehensive analysis
- **Prompt Caching**: ~90% cost reduction on repeated content
- **Output Chaining**: Results from one prompt feed into subsequent prompts
- **Multi-Part JSON Extraction**: Extract specific fields from previous outputs
- **Automatic Retry Logic**: Handles throttling and timeout errors gracefully
- **Flexible Configuration**: JSON-based prompt configuration without code changes
- **Regional Support**: Deployed in eu-west-1 for Claude 3.7 Sonnet access

## Architecture

```
Audio Upload → Transcribe Lambda → AWS Transcribe → EventBridge
                                                         ↓
Text Upload ──────────────────────────────→ Summarize Lambda
                                                    ↓
                                        Sequential Prompts
                                            ↓      ↓      ↓
                                        Analyze → Evaluate → Topics
                                                    ↓
                                        Results to S3 Summary/
```

## Quick Start

### Prerequisites

- AWS Account with Bedrock access (eu-west-1)
- Terraform installed
- AWS CLI configured
- Access to Claude 3.7 Sonnet model in eu-west-1

### Deployment

```bash
# 1. Clone/navigate to repository
cd PromptSequencing4

# 2. Run deployment script
./deploy.sh

# 3. Test with a file
aws s3 cp test_audio.mp3 s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/Banking/recordings/
```

### Manual Deployment

```bash
# Package lambdas
zip -j lambda-transcribe.py.zip lambda-transcribe.py
zip -j lambda-summarize.py.zip lambda-summarize.py

# Deploy infrastructure
terraform init
terraform plan
terraform apply

# Upload configuration files
aws s3 sync ./Uploadfiles/ s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/ConfigFiles/
```

## Project Structure

```
PromptSequencing4/
├── lambda-transcribe.py          # Transcription initiation
├── lambda-summarize.py           # Sequential prompt processing
├── main.tf                       # Terraform infrastructure
├── terraform.tfvars              # Terraform variables (eu-west-1)
├── deploy.sh                     # Automated deployment script
├── MIGRATION_GUIDE.md            # Comprehensive migration guide
├── README.md                     # This file
├── Uploadfiles/                  # Configuration files for S3
│   ├── prompt_configuration.json # Main prompt configuration
│   ├── summary_system_prompt.txt # Analysis system prompt
│   ├── summary_user_prompt.txt   # Analysis user prompt
│   ├── summary.json              # Analysis output schema
│   ├── evaluation_system_prompt.txt
│   ├── evaluation_user_prompt.txt
│   ├── evaluation.json
│   ├── topics_system_prompt.txt
│   ├── topics_user_prompt.txt
│   ├── topics.json
│   ├── sentiment_options.txt
│   └── ...
└── ipynb_to_integrate/
    └── fullanalysis.ipynb        # Original notebook (reference)
```

## S3 Folder Structure

```
s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/
├── Banking/
│   ├── recordings/        # Upload audio/text files here
│   ├── transcription/     # Formatted transcripts
│   └── Summary/          # Final analysis results (JSON)
└── ConfigFiles/          # Prompt configurations
    ├── prompt_configuration.json
    ├── summary_system_prompt.txt
    ├── summary_user_prompt.txt
    └── ...
```

## Usage

### Processing Audio Files

```bash
# Upload audio file
aws s3 cp call_recording.mp3 s3://bucket-name/Banking/recordings/

# System automatically:
# 1. Transcribes audio (lambda-transcribe)
# 2. Processes through sequential prompts (lambda-summarize)
# 3. Saves results to Banking/Summary/
```

### Processing Text Files

```bash
# Upload transcription directly
aws s3 cp transcription.txt s3://bucket-name/Banking/recordings/

# System automatically:
# 1. Detects text file
# 2. Processes through sequential prompts (lambda-summarize)
# 3. Saves results to Banking/Summary/
```

### Viewing Results

```bash
# List analysis results
aws s3 ls s3://bucket-name/Banking/Summary/

# Download result
aws s3 cp s3://bucket-name/Banking/Summary/call_123_analysis.json .

# View result
cat call_123_analysis.json | jq .
```

## Configuration

### Prompt Configuration (ConfigFiles/prompt_configuration.json)

```json
{
  "configurations": [
    {
      "prompt_name": "analyze_call",
      "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
      "temperature": 0.1,
      "system_prompt_file": "summary_system_prompt.txt",
      "user_prompt_file": "summary_user_prompt.txt",
      "additional_files": ["summary.json"],
      "use_previous_output_as": null,
      "use_caching": true,
      "json_extraction_mapping": null
    }
  ],
  "global_settings": {
    "max_retries": 5,
    "retry_delay_seconds": 30
  }
}
```

### Adding a New Prompt

1. Create prompt files in `Uploadfiles/`:
   - `new_system_prompt.txt`
   - `new_user_prompt.txt`

2. Add to `prompt_configuration.json`:
   ```json
   {
     "prompt_name": "new_analysis",
     "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
     "system_prompt_file": "new_system_prompt.txt",
     "user_prompt_file": "new_user_prompt.txt",
     "use_previous_output_as": "analyze_call",
     "use_caching": true
   }
   ```

3. Upload to S3:
   ```bash
   aws s3 cp Uploadfiles/prompt_configuration.json s3://bucket/ConfigFiles/
   ```

## Monitoring

### CloudWatch Logs

- Transcribe Lambda: `/aws/lambda/bll-sandbox-banking_ai_transcribe`
- Summarize Lambda: `/aws/lambda/bll-sandbox-banking_ai_summarize`

### Key Metrics

- **Token Usage**: Monitor cache creation/read tokens
- **Retry Counts**: Check if throttling is occurring
- **Error Rates**: Monitor failed prompts
- **Processing Time**: Track end-to-end latency

### View Logs

```bash
# Transcribe lambda logs
aws logs tail /aws/lambda/bll-sandbox-banking_ai_transcribe --follow

# Summarize lambda logs
aws logs tail /aws/lambda/bll-sandbox-banking_ai_summarize --follow
```

## Cost Optimization

### Prompt Caching Benefits

With caching enabled:
- First prompt: Creates cache (~8,000 tokens)
- Subsequent prompts: Read from cache (90% savings)
- **Total savings**: ~50% reduction per transcription

### Example Cost Comparison

| Scenario | Without Caching | With Caching | Savings |
|----------|----------------|--------------|---------|
| 3 prompts | 26,400 tokens | 13,260 tokens | 50% |
| 10 files/day | 264,000 tokens/day | 132,600 tokens/day | 50% |
| 300 files/month | 7.92M tokens/month | 3.98M tokens/month | 50% |

## Troubleshooting

### Common Issues

**"Failed to load prompt configuration"**
- Ensure `prompt_configuration.json` is in S3 ConfigFiles/
- Verify JSON is valid

**High retry counts**
- Check AWS Bedrock quotas
- Increase `retry_delay_seconds` in configuration

**No cache hits**
- Cache expires after 5 minutes (expected behavior)
- Each new transcription creates new cache

**JSON parsing errors**
- Check model output format
- Verify prompts request JSON output
- Review raw output in error logs

## Documentation

- **MIGRATION_GUIDE.md**: Comprehensive migration and configuration guide
- **Uploadfiles/prompt_configuration.json**: Configuration examples
- **ipynb_to_integrate/fullanalysis.ipynb**: Original notebook reference

## Development

### Local Testing

The lambda functions can be tested locally:

```python
# Test event for transcribe lambda
event = {
    "Records": [{
        "s3": {
            "bucket": {"name": "test-bucket"},
            "object": {"key": "Banking/recordings/test.mp3"}
        }
    }]
}

# Test event for summarize lambda (transcribe completion)
event = {
    "detail": {
        "TranscriptionJobName": "test-job-123"
    }
}
```

### Running Tests

```bash
# Validate Terraform
terraform validate

# Check JSON configuration
cat Uploadfiles/prompt_configuration.json | jq .

# Lint Python
pylint lambda-transcribe.py lambda-summarize.py
```

## Version History

- **v2.0** (2025-11-18): Sequential prompt processing
  - Multi-prompt support with output chaining
  - JSON extraction mapping
  - Retry logic
  - Prompt caching
  - Region: eu-west-1
  - Banking-only support

- **v1.0**: Original single-prompt architecture

## Support

For issues or questions:
1. Check CloudWatch logs for errors
2. Review MIGRATION_GUIDE.md
3. Verify configuration in S3
4. Check AWS Bedrock access for eu-west-1

## License

Internal use only - Bank Leumi
