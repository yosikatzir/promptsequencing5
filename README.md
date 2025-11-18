# Bank Leumi - AI Call Analysis System

Automated system for analyzing Bank Leumi customer service call recordings using AWS Transcribe and Claude AI. Processes Hebrew language calls through multiple sequential AI prompts to generate comprehensive analysis including summaries, agent evaluations, and topic classifications.

## Key Features

- **Multi-Input Support** - Accepts audio files, plain text transcriptions, or AWS Transcribe JSON
- **Sequential AI Analysis** - Three specialized Claude 3.7 Sonnet prompts for comprehensive evaluation
- **Intelligent Caching** - Up to 90% cost reduction through prompt caching on all prompts
- **Speaker Identification** - Automatic speaker labeling with support for up to 20 speakers
- **Hebrew Language** - Full support for Hebrew transcription and analysis
- **PII Protection** - Automatic redaction of sensitive customer information
- **Automatic Cleanup** - Source files deleted after successful processing
- **Retry Logic** - Handles throttling and timeout errors with exponential backoff

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        INPUT (S3 Upload)                            │
│  Banking/recordings/  →  Audio (.mp3, .wav, .m4a, .mp4)            │
│                      →  Text (.txt)                                 │
│                      →  JSON (.json - Transcribe format)            │
└────────────────────────┬────────────────────────────────────────────┘
                         │
                         ▼
           ┌─────────────────────────────┐
           │  Transcribe Lambda          │
           │  - Detects file type        │
           │  - Starts transcription job │
           │  - Pass-through for text    │
           └─────────────┬───────────────┘
                         │
                         ▼
           ┌─────────────────────────────┐
           │  AWS Transcribe Service     │
           │  - Hebrew language (he-IL)  │
           │  - Speaker labeling         │
           │  - JSON output              │
           └─────────────┬───────────────┘
                         │
                         ▼ EventBridge
           ┌─────────────────────────────────────────────────┐
           │  Summarize Lambda (Sequential Processing)       │
           │                                                  │
           │  Prompt 1: Call Analysis                        │
           │  ├─ Validity check                              │
           │  ├─ Concise summary (Hebrew)                    │
           │  ├─ Detailed summary (Hebrew)                   │
           │  ├─ Sentiment analysis                          │
           │  └─ Agent commitments detection                 │
           │                                                  │
           │  Prompt 2: Agent Evaluation                     │
           │  ├─ Call opening quality                        │
           │  ├─ Customer identification compliance          │
           │  ├─ Professionalism scoring                     │
           │  ├─ Solution quality                            │
           │  └─ Call closing evaluation                     │
           │                                                  │
           │  Prompt 3: Topic Classification                 │
           │  ├─ Banking topic detection                     │
           │  ├─ Subtopic classification                     │
           │  ├─ Time allocation percentages                 │
           │  └─ Agent activity metrics                      │
           └─────────────┬───────────────────────────────────┘
                         │
                         ▼
           ┌─────────────────────────────┐
           │  OUTPUT (S3)                │
           │  Banking/Summary/           │
           │  └─ {filename}_analysis.json│
           │                             │
           │  Banking/transcription/     │
           │  ├─ {filename}.json         │
           │  └─ {filename}.txt          │
           └─────────────────────────────┘
```

## Quick Start

### Prerequisites

- AWS Account with Bedrock access in eu-west-1
- Claude 3.7 Sonnet model enabled
- Terraform 1.0+
- AWS CLI configured

### Deployment

```bash
# 1. Navigate to project directory
cd promptsequencing5

# 2. Package Lambda functions
zip -j lambda-transcribe.py.zip lambda-transcribe.py
zip -j lambda-summarize.py.zip lambda-summarize.py

# 3. Download ffmpeg layer (required for transcribe lambda)
# Create ffmpeg.zip with ffmpeg binary for Lambda layer

# 4. Initialize and deploy infrastructure
terraform init
terraform plan
terraform apply

# The apply will:
# - Create S3 bucket: bll-sandbox-banking-ai-core-bucket-eu-west-1
# - Upload all configuration files from Uploadfiles/ to ConfigFiles/
# - Create Lambda functions with IAM roles
# - Set up S3 event triggers and EventBridge rules
```

### Testing

```bash
# Test with audio file
aws s3 cp test_recording.mp3 s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/Banking/recordings/

# Test with text transcription
aws s3 cp transcription.txt s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/Banking/recordings/

# Monitor processing
aws logs tail /aws/lambda/bll-sandbox-banking_ai_summarize --follow
```

## Project Structure

```
promptsequencing5/
├── lambda-transcribe.py          # Handles S3 uploads, starts transcription
├── lambda-summarize.py           # Sequential AI prompt processing engine
├── main.tf                       # Infrastructure: S3, Lambda, IAM, Events
├── providers.tf                  # AWS provider config, S3 backend
├── vars.tf                       # Variable definitions
├── terraform.tfvars              # Environment values (sandbox, eu-west-1)
├── catagoryjson_full.json        # Hebrew banking topic catalog (reference)
└── Uploadfiles/                  # Configuration files → S3 ConfigFiles/
    ├── prompt_configuration.json # Main prompt sequence configuration
    ├── generic_system_prompt.txt # Shared system prompt for all tasks
    ├── summary_user_prompt.txt   # Prompt 1: Call analysis
    ├── summary.json              # Prompt 1: Output schema
    ├── sentiment_options.txt     # Allowed sentiment values
    ├── evaluation_user_prompt.txt# Prompt 2: Agent evaluation
    ├── evaluation.json           # Prompt 2: Output schema
    ├── topics_user_prompt.txt    # Prompt 3: Topic classification
    └── topics.json               # Topic/subtopic catalog (8KB)
```

## S3 Bucket Organization

```
s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/
│
├── Banking/
│   ├── recordings/           # INPUT: Upload files here
│   │   ├── *.mp3, *.wav      # Audio files → transcription
│   │   ├── *.txt             # Text files → direct analysis
│   │   └── *.json            # Transcribe JSON → direct analysis
│   │
│   ├── transcription/        # OUTPUT: Formatted transcripts
│   │   ├── {filename}.json   # AWS Transcribe JSON (with speaker labels)
│   │   └── {filename}.txt    # Formatted text (Speaker_0: ...)
│   │
│   ├── Summary/              # OUTPUT: Analysis results
│   │   └── {filename}_analysis.json
│   │
│   └── transcripts/          # TEMPORARY: Auto-deleted after processing
│       └── {job}-transcript.json
│
└── ConfigFiles/              # Prompt configurations (from Uploadfiles/)
    ├── prompt_configuration.json
    ├── generic_system_prompt.txt
    ├── summary_user_prompt.txt
    ├── summary.json
    ├── sentiment_options.txt
    ├── evaluation_user_prompt.txt
    ├── evaluation.json
    ├── topics_user_prompt.txt
    └── topics.json
```

## How It Works

### Input Processing

The system supports three input types:

**1. Audio Files** (.mp3, .wav, .m4a, .mp4)
- Uploaded to `Banking/recordings/`
- Triggers `transcribe_lambda`
- AWS Transcribe processes with Hebrew language (he-IL)
- Speaker labels enabled (up to 20 speakers)
- Output JSON → EventBridge → `summarize_lambda`

**2. Text Files** (.txt)
- Uploaded to `Banking/recordings/`
- Directly triggers `summarize_lambda`
- Used as-is for analysis
- Original file deleted after processing

**3. JSON Files** (.json)
- Uploaded to `Banking/recordings/`
- Must match AWS Transcribe JSON format
- Directly triggers `summarize_lambda`
- Extracts speaker-labeled text
- Saves formatted .txt to `transcription/`
- Original JSON deleted after processing

### Sequential AI Analysis

All calls are processed through three sequential Claude 3.7 Sonnet prompts:

#### Prompt 1: Call Analysis (`analyze_call`)
- **Purpose**: Understand the call content
- **Outputs**:
  - `valid`: true/false - Is this a real conversation?
  - `concise_summary`: 1-2 sentence Hebrew summary
  - `detailed_summary`: Numbered points in Hebrew
  - `call_sentiment`: From predefined options
  - `agent_commitments`: Did agent make commitments?
- **Early Exit**: If `valid: false`, stops processing

#### Prompt 2: Agent Evaluation (`agent_evaluation`)
- **Purpose**: Score agent performance per Bank Leumi protocols
- **Categories**:
  - Call opening (introduction, taking ownership)
  - Customer identification (security compliance)
  - Professionalism (knowledge, guidance)
  - Solution quality (needs identification)
  - Digital channel referrals
  - Call closing (expectations, farewell)
- **Scoring**: Mix of Yes/No/N-A and numeric scales (1-5, 1-10)
- **Output**: Hebrew comments with specific examples

#### Prompt 3: Topic Classification (`detect_topics`)
- **Purpose**: Categorize call topics and time allocation
- **Outputs**:
  - `actual_customer_call`: true/false
  - `topics`: Banking topics from catalog (ordered by time)
  - `agent_metrics`: Time spent on activities (identification, authentication, holds, etc.)
  - `open_topic`: Single AI-identified theme not in catalog
- **Time Allocation**: All percentages must sum to 100%

### File Processing & Cleanup

After successful analysis:

| Event Type | Saves | Deletes |
|------------|-------|---------|
| **Transcription** | transcription/*.json<br>transcription/*.txt<br>Summary/*_analysis.json | recordings/{audio}<br>transcripts/{job}.json |
| **Text Upload** | Summary/*_analysis.json | recordings/{file}.txt |
| **JSON Upload** | transcription/*.txt<br>Summary/*_analysis.json | recordings/{file}.json |

## Configuration

### Prompt Configuration File

Located at `ConfigFiles/prompt_configuration.json` in S3:

```json
{
  "configurations": [
    {
      "prompt_name": "analyze_call",
      "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
      "temperature": 0.1,
      "top_p": 0.1,
      "max_tokens": 4096,
      "system_prompt_file": "generic_system_prompt.txt",
      "user_prompt_file": "summary_user_prompt.txt",
      "additional_files": ["summary.json", "sentiment_options.txt"],
      "use_previous_output_as": null,
      "use_caching": true,
      "json_extraction_mapping": null
    },
    {
      "prompt_name": "agent_evaluation",
      "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
      "temperature": 0.2,
      "top_p": 0.9,
      "max_tokens": 4096,
      "system_prompt_file": "generic_system_prompt.txt",
      "user_prompt_file": "evaluation_user_prompt.txt",
      "additional_files": ["evaluation.json"],
      "use_previous_output_as": null,
      "use_caching": true,
      "json_extraction_mapping": null
    },
    {
      "prompt_name": "detect_topics",
      "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
      "temperature": 0.1,
      "top_p": 0.9,
      "max_tokens": 2048,
      "system_prompt_file": "generic_system_prompt.txt",
      "user_prompt_file": "topics_user_prompt.txt",
      "additional_files": ["topics.json"],
      "use_previous_output_as": null,
      "use_caching": true,
      "json_extraction_mapping": null
    }
  ],
  "global_settings": {
    "max_retries": 5,
    "retry_delay_seconds": 30,
    "region": "eu-west-1",
    "retry_on_errors": [
      "ThrottlingException",
      "ModelTimeoutException",
      "ServiceQuotaExceededException"
    ]
  }
}
```

### Configuration Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `prompt_name` | string | Unique identifier for this analysis stage |
| `model_id` | string | Bedrock model ID (Claude 3.7 Sonnet in eu-west-1) |
| `temperature` | float | Model creativity (0.0-1.0) |
| `top_p` | float | Nucleus sampling threshold |
| `max_tokens` | int | Maximum output tokens |
| `system_prompt_file` | string | System prompt filename in ConfigFiles/ |
| `user_prompt_file` | string | User prompt filename in ConfigFiles/ |
| `additional_files` | array | Extra files (schemas, catalogs, options) |
| `use_previous_output_as` | string\|null | Insert full output from another prompt |
| `use_caching` | boolean | Enable prompt caching for this prompt |
| `json_extraction_mapping` | object\|null | Extract specific JSON fields from previous outputs |

### Modifying Prompts

To update analysis behavior without code changes:

```bash
# 1. Edit local configuration
nano Uploadfiles/summary_user_prompt.txt

# 2. Upload to S3
aws s3 cp Uploadfiles/summary_user_prompt.txt \
  s3://bll-sandbox-banking-ai-core-bucket-eu-west-1/ConfigFiles/

# 3. Changes take effect immediately on next call
```

### Adding a New Prompt

1. Create prompt files:
```bash
nano Uploadfiles/my_new_analysis_system_prompt.txt
nano Uploadfiles/my_new_analysis_user_prompt.txt
nano Uploadfiles/my_new_analysis.json  # Output schema
```

2. Add to `prompt_configuration.json`:
```json
{
  "prompt_name": "my_new_analysis",
  "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
  "temperature": 0.1,
  "top_p": 0.9,
  "max_tokens": 4096,
  "system_prompt_file": "my_new_analysis_system_prompt.txt",
  "user_prompt_file": "my_new_analysis_user_prompt.txt",
  "additional_files": ["my_new_analysis.json"],
  "use_previous_output_as": "analyze_call",
  "use_caching": false,
  "json_extraction_mapping": {
    "{{summary}}": "analyze_call.concise_summary"
  }
}
```

3. Upload to S3:
```bash
aws s3 sync Uploadfiles/ s3://bucket/ConfigFiles/
```

## Prompt Caching Strategy

The system uses Claude's prompt caching to reduce costs:

### How It Works

Each prompt can enable caching with `use_caching: true`. Cached content:
1. System prompt
2. Additional files (schemas, catalogs)
3. Transcription text

The cache is shared across all prompts processing the same call, resulting in:
- **First prompt**: Creates cache (~8,000-12,000 tokens)
- **Subsequent prompts**: Read from cache (90% cost reduction)

### Current Configuration

All three prompts have `use_caching: true`, enabling maximum savings:

```
Prompt 1 (analyze_call):     Creates cache
Prompt 2 (agent_evaluation): Reads cache (90% savings)
Prompt 3 (detect_topics):    Reads cache (90% savings)
```

### Cost Example

Typical 5-minute call (~2,500 word transcription):

| Item | Without Caching | With Caching | Savings |
|------|----------------|--------------|---------|
| Input tokens (3 prompts) | 36,000 | 18,540 | 48% |
| Cost per call | $0.18 | $0.093 | 48% |
| 100 calls/day | $18/day | $9.30/day | $260/month |

**Note**: Cache expires after 5 minutes. Each new transcription creates a new cache.

## Infrastructure Details

### Lambda Functions

**Transcribe Lambda** (`bll-sandbox-banking_ai_transcribe`)
- Runtime: Python 3.11
- Memory: 128 MB
- Timeout: 90 seconds
- Triggers: S3 ObjectCreated in `Banking/recordings/`
- Environment: `AUDIO_LANGUAGE=he-IL`

**Summarize Lambda** (`bll-sandbox-banking_ai_summarize`)
- Runtime: Python 3.11
- Memory: 128 MB
- Timeout: 240 seconds (4 minutes)
- Triggers:
  - EventBridge (transcription completion)
  - S3 ObjectCreated for .txt/.json in `Banking/recordings/`

### IAM Permissions

**Transcribe Lambda Role**:
- S3: GetObject, PutObject, DeleteObject
- Transcribe: StartTranscriptionJob
- CloudWatch Logs: Write

**Summarize Lambda Role**:
- S3: GetObject, PutObject, DeleteObject
- Transcribe: GetTranscriptionJob, DeleteTranscriptionJob
- Bedrock: InvokeModel
- CloudWatch Logs: Write

### S3 Bucket Configuration

- **Encryption**: AES256
- **Versioning**: Enabled
- **Public Access**: Blocked
- **Naming**: `bll-{env}-banking-ai-core-bucket-{region}`

## Monitoring & Debugging

### CloudWatch Logs

```bash
# Transcribe Lambda logs
aws logs tail /aws/lambda/bll-sandbox-banking_ai_transcribe --follow

# Summarize Lambda logs
aws logs tail /aws/lambda/bll-sandbox-banking_ai_summarize --follow

# Filter for errors
aws logs filter-pattern /aws/lambda/bll-sandbox-banking_ai_summarize \
  --filter-pattern "ERROR"
```

### Key Log Indicators

**Successful Processing**:
```
Processing prompt 1/3: analyze_call
  Input tokens: 8,543
  Output tokens: 412
  Cache creation: 8,234 tokens

Processing prompt 2/3: agent_evaluation
  Input tokens: 1,234
  Output tokens: 856
  Cache read: 8,234 tokens

Summary saved to: Banking/Summary/call_123_analysis.json
```

**Error Patterns**:
```
CRITICAL ERROR: Failed to parse JSON output for agent_evaluation
CRITICAL ERROR: Bedrock invocation failed after 5 retries
Error loading ConfigFiles/prompt_configuration.json from S3
```

### Token Usage Tracking

Each analysis result includes detailed usage statistics:

```json
{
  "usage_summary": {
    "by_prompt": {
      "analyze_call": {
        "input_tokens": 8543,
        "output_tokens": 412,
        "cache_creation_input_tokens": 8234,
        "cache_read_input_tokens": 0
      },
      "agent_evaluation": {
        "input_tokens": 1234,
        "output_tokens": 856,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 8234
      }
    },
    "totals": {
      "input_tokens": 12054,
      "output_tokens": 2145,
      "cache_creation_input_tokens": 8234,
      "cache_read_input_tokens": 16468
    }
  }
}
```

## Troubleshooting

### Common Issues

**"Failed to load prompt configuration"**
```bash
# Check file exists
aws s3 ls s3://bucket/ConfigFiles/prompt_configuration.json

# Validate JSON syntax
aws s3 cp s3://bucket/ConfigFiles/prompt_configuration.json - | jq .

# Re-upload if needed
aws s3 cp Uploadfiles/prompt_configuration.json s3://bucket/ConfigFiles/
```

**"CRITICAL ERROR: Failed to parse JSON output"**
- Model returned non-JSON or markdown-wrapped JSON
- Check raw output in CloudWatch logs
- Verify prompt explicitly requests pure JSON (no markdown)
- Check `extract_json_from_text()` function handles the format

**High retry counts / ThrottlingException**
```bash
# Check current quotas
aws service-quotas get-service-quota \
  --service-code bedrock \
  --quota-code L-xx \
  --region eu-west-1

# Increase retry delay in config
"global_settings": {
  "retry_delay_seconds": 60  # Increase from 30
}
```

**No cache hits despite use_caching: true**
- Cache expires after 5 minutes (expected behavior)
- Each new call creates a new cache
- Cache only applies to prompts processing the same transcription sequentially
- Verify `cache_creation_input_tokens` > 0 on first prompt
- Check `cache_read_input_tokens` > 0 on subsequent prompts

**Transcription not starting**
```bash
# Check S3 event notification
aws s3api get-bucket-notification-configuration \
  --bucket bll-sandbox-banking-ai-core-bucket-eu-west-1

# Verify Lambda has S3 invoke permission
aws lambda get-policy \
  --function-name bll-sandbox-banking_ai_transcribe
```

**Missing output files**
- Check Lambda logs for errors during processing
- Verify analysis completed successfully (200 status)
- Confirm S3 write permissions
- Check if early exit occurred (`valid: false` on first prompt)

## Security & Compliance

### PII Protection

The system automatically redacts sensitive information from all outputs:

**Redacted Data**:
- National ID numbers, passport numbers
- Account numbers, credit card numbers
- Phone numbers, email addresses
- Physical addresses
- Passwords, PINs, security answers

**Preserved Data**:
- Monetary amounts and fees
- Dates and timeframes
- Transaction types
- Product names
- City/branch names (not street addresses)

### Data Retention

- **Input files**: Deleted after successful processing
- **Transcriptions**: Retained in `Banking/transcription/`
- **Analysis results**: Retained in `Banking/Summary/`
- **Temporary files**: Auto-deleted from `Banking/transcripts/`

Configure S3 lifecycle rules for automated cleanup:

```bash
# Example: Delete transcriptions after 90 days
aws s3api put-bucket-lifecycle-configuration \
  --bucket bll-sandbox-banking-ai-core-bucket-eu-west-1 \
  --lifecycle-configuration file://lifecycle.json
```

### Network Security

The infrastructure includes commented VPC configuration:

```hcl
# Uncomment in main.tf to enable VPC deployment
vpc_config {
  subnet_ids         = data.aws_subnets.ai.ids
  security_group_ids = [aws_security_group.ai.id]
}
```

## Advanced Features

### Output Chaining

Use previous prompt outputs in subsequent prompts:

**Full Output Insertion**:
```json
{
  "prompt_name": "my_prompt",
  "use_previous_output_as": "analyze_call"
}
```

This inserts the entire JSON output from `analyze_call` into the user prompt.

**Selective Field Extraction**:
```json
{
  "prompt_name": "my_prompt",
  "json_extraction_mapping": {
    "{{summary}}": "analyze_call.concise_summary",
    "{{sentiment}}": "analyze_call.call_sentiment"
  }
}
```

Reference `{{summary}}` in your prompt file, and it will be replaced with the actual value.

### Fallback Configuration

If `prompt_configuration.json` fails to load, the system uses a hardcoded fallback:

```python
# lambda-summarize.py:121-145
def get_fallback_configuration():
    return {
        "configurations": [{
            "prompt_name": "analyze_call",
            "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
            # ... minimal config
        }]
    }
```

This ensures the system remains operational even with configuration errors.

### Early Exit on Invalid Calls

The first prompt can return `valid: false` for non-conversations (noise, wrong files, etc.). The system stops processing and returns results immediately:

```python
# lambda-summarize.py:404-407
if idx == 1 and isinstance(output_json, dict) and 'valid' in output_json:
    if not output_json.get('valid', True):
        print(f"First prompt returned valid=False. Stopping analysis.")
        break
```

## Development

### Local Testing

Test Lambda functions locally with sample events:

**Transcribe Lambda** (audio upload):
```python
event = {
    "Records": [{
        "s3": {
            "bucket": {"name": "bll-sandbox-banking-ai-core-bucket-eu-west-1"},
            "object": {"key": "Banking/recordings/test.mp3"}
        }
    }]
}
```

**Summarize Lambda** (transcription completion):
```python
event = {
    "detail": {
        "TranscriptionJobName": "test-job-123-uuid"
    }
}
```

**Summarize Lambda** (text upload):
```python
event = {
    "Records": [{
        "s3": {
            "bucket": {"name": "bll-sandbox-banking-ai-core-bucket-eu-west-1"},
            "object": {"key": "Banking/recordings/test.txt"}
        }
    }]
}
```

### Terraform Validation

```bash
# Validate configuration
terraform validate

# Plan changes
terraform plan

# Format files
terraform fmt

# Show current state
terraform show
```

### Configuration Validation

```bash
# Validate all JSON files
for f in Uploadfiles/*.json; do
  echo "Checking $f"
  jq . "$f" > /dev/null && echo "✓ Valid" || echo "✗ Invalid"
done

# Test prompt configuration
jq '.configurations | length' Uploadfiles/prompt_configuration.json
jq '.global_settings.max_retries' Uploadfiles/prompt_configuration.json
```

## Version History

**v2.0** (Current - 2025-11-18)
- Three-stage sequential analysis pipeline
- All prompts use prompt caching for maximum savings
- Hebrew language support for transcription and analysis
- PII redaction in system prompts
- Automatic source file cleanup
- Comprehensive token usage tracking
- Early exit on invalid calls
- Support for text and JSON input files
- Claude 3.7 Sonnet (eu-west-1)

**v1.0**
- Single-prompt architecture
- Basic transcription and summarization

## Support & Troubleshooting

For issues:

1. **Check CloudWatch logs** for detailed error messages
2. **Verify S3 configuration** and file locations
3. **Confirm Bedrock access** for Claude 3.7 Sonnet in eu-west-1
4. **Review IAM permissions** for Lambda functions
5. **Validate JSON configuration** files for syntax errors
6. **Check quotas** if experiencing throttling

## License

Internal use only - Bank Leumi

---

**Deployed Environment**: Sandbox
**Region**: eu-west-1
**Bucket**: `bll-sandbox-banking-ai-core-bucket-eu-west-1`
**Last Updated**: 2025-11-18
