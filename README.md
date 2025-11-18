# Banking AI - Sequential Prompt Processing System

AI-powered call analysis system that processes banking call recordings through AWS Transcribe and multiple sequential Claude AI prompts with intelligent caching and output chaining.

## Key Features

- **Sequential Prompt Processing** - Chain multiple specialized prompts for comprehensive analysis
- **Prompt Caching** - Achieve ~90% cost reduction on repeated content
- **Output Chaining** - Feed results from one prompt into subsequent prompts
- **Multi-Part JSON Extraction** - Extract specific fields from previous outputs
- **Automatic Retry Logic** - Gracefully handle throttling and timeout errors
- **Configuration-Driven** - Update prompts via JSON without code changes
- **Regional Deployment** - EU-west-1 for Claude 3.7 Sonnet access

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
- Claude 3.7 Sonnet model access

### Deploy

```bash
# Clone repository
cd promptsequencing5

# Deploy infrastructure
terraform init
terraform apply

# Package and upload lambdas
zip -j lambda-transcribe.py.zip lambda-transcribe.py
zip -j lambda-summarize.py.zip lambda-summarize.py

# Upload to S3 (update bucket name)
aws s3 cp lambda-transcribe.py.zip s3://YOUR-BUCKET/
aws s3 cp lambda-summarize.py.zip s3://YOUR-BUCKET/
```

### Test

```bash
# Upload test file
aws s3 cp test_audio.mp3 s3://YOUR-BUCKET/Banking/recordings/

# Monitor logs
aws logs tail /aws/lambda/bll-sandbox-banking_ai_summarize --follow
```

## Usage

### Process Audio Files

Upload audio files to trigger automatic transcription and analysis:

```bash
aws s3 cp call_recording.mp3 s3://YOUR-BUCKET/Banking/recordings/
```

System automatically:
1. Transcribes audio via AWS Transcribe
2. Processes through sequential prompts
3. Saves JSON results to `Banking/Summary/`

### Process Text Files

Skip transcription by uploading text directly:

```bash
aws s3 cp transcription.txt s3://YOUR-BUCKET/Banking/recordings/
```

### View Results

```bash
# List results
aws s3 ls s3://YOUR-BUCKET/Banking/Summary/

# Download and view
aws s3 cp s3://YOUR-BUCKET/Banking/Summary/call_123_analysis.json .
cat call_123_analysis.json | jq .
```

## Configuration

### Prompt Configuration Structure

Create `ConfigFiles/prompt_configuration.json` in S3:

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
    },
    {
      "prompt_name": "evaluate_call",
      "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
      "temperature": 0.1,
      "system_prompt_file": "evaluation_system_prompt.txt",
      "user_prompt_file": "evaluation_user_prompt.txt",
      "use_previous_output_as": "analyze_call",
      "use_caching": false,
      "json_extraction_mapping": {
        "{{summary}}": "analyze_call.summary"
      }
    }
  ],
  "global_settings": {
    "max_retries": 5,
    "retry_delay_seconds": 30
  }
}
```

### Configuration Parameters

| Parameter | Description |
|-----------|-------------|
| `prompt_name` | Unique identifier for this prompt |
| `model_id` | Bedrock model ID |
| `temperature` | Model temperature (0-1) |
| `system_prompt_file` | System prompt filename in ConfigFiles/ |
| `user_prompt_file` | User prompt filename in ConfigFiles/ |
| `additional_files` | Extra files to load (schemas, examples) |
| `use_previous_output_as` | Insert output from another prompt |
| `use_caching` | Enable prompt caching (first prompt only) |
| `json_extraction_mapping` | Extract specific JSON fields from previous outputs |

### Adding a New Prompt

1. Create prompt files:
   - `new_system_prompt.txt`
   - `new_user_prompt.txt`

2. Add configuration entry:
   ```json
   {
     "prompt_name": "new_analysis",
     "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
     "system_prompt_file": "new_system_prompt.txt",
     "user_prompt_file": "new_user_prompt.txt",
     "use_previous_output_as": "analyze_call"
   }
   ```

3. Upload to S3:
   ```bash
   aws s3 sync ./ConfigFiles/ s3://YOUR-BUCKET/ConfigFiles/
   ```

## Project Structure

```
promptsequencing5/
├── lambda-transcribe.py          # Initiates AWS Transcribe jobs
├── lambda-summarize.py           # Sequential prompt processor
├── main.tf                       # Core infrastructure
├── providers.tf                  # Terraform providers
├── vars.tf                       # Variable definitions
├── terraform.tfvars              # Variable values
└── README.md                     # This file
```

## S3 Bucket Organization

```
s3://YOUR-BUCKET/
├── Banking/
│   ├── recordings/        # Input: audio/text files
│   ├── transcription/     # Formatted transcripts
│   └── Summary/          # Output: analysis results (JSON)
└── ConfigFiles/          # Prompt configurations
    ├── prompt_configuration.json
    ├── summary_system_prompt.txt
    ├── summary_user_prompt.txt
    ├── evaluation_system_prompt.txt
    ├── evaluation_user_prompt.txt
    ├── topics_system_prompt.txt
    └── topics_user_prompt.txt
```

## Cost Optimization

### Prompt Caching Impact

Enable caching on your first prompt to achieve significant savings:

- **First prompt**: Creates cache (~8,000 tokens)
- **Subsequent prompts**: Read from cache (90% cost reduction)
- **Overall savings**: ~50% per transcription

### Cost Comparison Example

| Volume | Without Caching | With Caching | Savings |
|--------|----------------|--------------|---------|
| 3 prompts | 26,400 tokens | 13,260 tokens | 50% |
| 10 files/day | 264,000 tokens | 132,600 tokens | 50% |
| 300 files/month | 7.92M tokens | 3.98M tokens | 50% |

**Note**: Cache expires after 5 minutes. Each new transcription creates a new cache.

## Monitoring

### CloudWatch Logs

```bash
# Transcribe Lambda
aws logs tail /aws/lambda/bll-sandbox-banking_ai_transcribe --follow

# Summarize Lambda
aws logs tail /aws/lambda/bll-sandbox-banking_ai_summarize --follow
```

### Key Metrics to Monitor

- **Token Usage** - Cache creation vs. cache read tokens
- **Retry Counts** - Indicates throttling issues
- **Error Rates** - Failed prompts or parsing errors
- **Processing Time** - End-to-end latency

## Troubleshooting

### Common Issues

**Failed to load prompt configuration**
```
✓ Ensure prompt_configuration.json exists in S3 ConfigFiles/
✓ Validate JSON syntax with: cat config.json | jq .
```

**High retry counts**
```
✓ Check AWS Bedrock quotas in console
✓ Increase retry_delay_seconds in configuration
✓ Consider rate limit increase request
```

**No cache hits**
```
✓ Cache expires after 5 minutes (expected)
✓ Each new transcription creates new cache
✓ Only first prompt should use_caching: true
```

**JSON parsing errors**
```
✓ Verify prompts explicitly request JSON output
✓ Check raw model output in CloudWatch logs
✓ Ensure output matches expected schema
```

**Permission errors**
```
✓ Verify Lambda IAM roles have S3 and Bedrock permissions
✓ Check bucket policies allow Lambda access
✓ Confirm Bedrock model access in eu-west-1
```

## Development

### Local Testing

Test lambda functions locally with sample events:

```python
# Transcribe Lambda event
event = {
    "Records": [{
        "s3": {
            "bucket": {"name": "YOUR-BUCKET"},
            "object": {"key": "Banking/recordings/test.mp3"}
        }
    }]
}

# Summarize Lambda event
event = {
    "detail": {
        "TranscriptionJobName": "test-job-123"
    }
}
```

### Validation

```bash
# Validate Terraform
terraform validate
terraform plan

# Check JSON syntax
cat ConfigFiles/prompt_configuration.json | jq .

# Lint Python
pylint lambda-transcribe.py lambda-summarize.py
```

## Advanced Features

### Output Chaining

Chain prompts together by referencing previous outputs:

```json
{
  "prompt_name": "evaluation",
  "use_previous_output_as": "analyze_call"
}
```

The entire output from `analyze_call` is inserted into the user prompt.

### JSON Extraction Mapping

Extract specific fields from previous JSON outputs:

```json
{
  "prompt_name": "topics",
  "json_extraction_mapping": {
    "{{summary}}": "analyze_call.summary",
    "{{sentiment}}": "analyze_call.sentiment"
  }
}
```

Use tags like `{{summary}}` in your prompt files, and they'll be replaced with values from previous outputs.

### Multi-Stage Analysis

Example three-stage pipeline:

1. **Analyze** - Extract transcript summary and key points (cached)
2. **Evaluate** - Score call quality using summary
3. **Topics** - Identify discussion topics using key points

Each stage builds on the previous, with selective field extraction for efficiency.

## Security Considerations

- Lambda functions run with least-privilege IAM roles
- S3 buckets should have encryption enabled
- Consider VPC endpoints for Bedrock/Transcribe
- Audio files may contain sensitive data - apply appropriate retention policies
- Configure S3 lifecycle rules for automated cleanup

## Version History

**v2.0** (Current)
- Sequential prompt processing with chaining
- JSON extraction mapping
- Automatic retry logic with exponential backoff
- Prompt caching support
- EU-west-1 deployment for Claude 3.7 Sonnet

**v1.0**
- Single-prompt architecture
- Basic transcription and summarization

## Support

For issues:

1. Check CloudWatch logs for detailed error messages
2. Verify S3 configuration and file locations
3. Confirm AWS Bedrock access in eu-west-1
4. Review IAM permissions for Lambda functions

## License

Internal use only - Bank Leumi
