import boto3
from urllib.parse import urlparse
import json
import os
import datetime
import time
import re
from typing import Dict, List, Any, Optional, Tuple

# Initialize AWS clients
transcribe_client = boto3.client("transcribe")
s3_client = boto3.client('s3')
bedrock_runtime = boto3.client("bedrock-runtime", region_name="eu-west-1")


def decimal_to_time(decimal_hours):
    """Convert decimal hours to time string."""
    total_seconds = int(decimal_hours)
    time_delta = datetime.timedelta(seconds=total_seconds)
    time_string = str(time_delta)
    time_string = time_string[2:]
    return time_string


def extract_json_from_text(text: str) -> str:
    """Extract JSON from text that might contain markdown or other formatting."""
    text = text.strip()

    # Remove markdown code blocks
    if '```json' in text:
        text = text.split('```json')[1].split('```')[0]
    elif '```' in text:
        # Find content between any ``` markers
        parts = text.split('```')
        if len(parts) >= 3:
            text = parts[1]

    text = text.strip()

    # Find first { and last }
    start = text.find('{')
    end = text.rfind('}')

    if start != -1 and end != -1 and end > start:
        text = text[start:end+1]

    return text


def get_nested_value(data: Dict, path: str) -> Any:
    """
    Extract nested value from dictionary using dot notation.
    Example: get_nested_value(data, "analyze_call.summary")
    """
    keys = path.split('.')
    value = data
    for key in keys:
        if isinstance(value, dict) and key in value:
            value = value[key]
        else:
            return None
    return value


def replace_json_extraction_tags(text: str, previous_outputs: Dict, mapping: Dict) -> str:
    """
    Replace tags in text with extracted values from previous JSON outputs.

    Args:
        text: The text containing tags to replace
        previous_outputs: Dictionary of previous prompt outputs
        mapping: Dictionary mapping tags to JSON paths (e.g., {"{{summary}}": "analyze_call.summary"})

    Returns:
        Text with tags replaced by extracted values
    """
    if not mapping:
        return text

    for tag, json_path in mapping.items():
        value = get_nested_value(previous_outputs, json_path)
        if value is not None:
            # Convert value to string if it's not already
            if isinstance(value, (dict, list)):
                value_str = json.dumps(value, ensure_ascii=False, indent=2)
            else:
                value_str = str(value)
            text = text.replace(tag, value_str)

    return text


def load_file_from_s3(bucket: str, key: str) -> str:
    """Load file content from S3."""
    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        content = response["Body"].read().decode('utf-8')
        return content
    except Exception as e:
        print(f"Error loading {key} from S3: {e}")
        return ""


def load_prompt_configuration(bucket: str) -> Dict:
    """Load prompt configuration from S3."""
    config_key = "ConfigFiles/prompt_configuration.json"
    config_content = load_file_from_s3(bucket, config_key)

    if not config_content:
        print("Failed to load prompt configuration, using fallback")
        return get_fallback_configuration()

    try:
        config = json.loads(config_content)
        return config
    except json.JSONDecodeError as e:
        print(f"Error parsing prompt configuration: {e}")
        return get_fallback_configuration()


def get_fallback_configuration() -> Dict:
    """Return fallback configuration if loading fails."""
    return {
        "configurations": [
            {
                "prompt_name": "analyze_call",
                "model_id": "eu.anthropic.claude-3-7-sonnet-20250219-v1:0",
                "temperature": 0.1,
                "top_p": 0.1,
                "max_tokens": 4096,
                "system_prompt_file": "SystemPrompt.txt",
                "user_prompt_file": "UserPrompt.txt",
                "additional_files": [],
                "use_previous_output_as": None,
                "use_caching": False,
                "json_extraction_mapping": None
            }
        ],
        "global_settings": {
            "max_retries": 5,
            "retry_delay_seconds": 30,
            "region": "eu-west-1",
            "retry_on_errors": ["ThrottlingException", "ModelTimeoutException", "ServiceQuotaExceededException"]
        }
    }


def invoke_bedrock_with_retry(
    prompt_name: str,
    model_id: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    top_p: float,
    max_tokens: int,
    use_caching: bool = True,
    additional_files_content: List[Dict[str, str]] = None,
    transcription: str = None,
    cache_transcription: bool = True,
    max_retries: int = 5,
    retry_delay: int = 30
) -> Dict[str, Any]:
    """
    Invoke Bedrock model with proper prompt caching and retry logic.

    Caching strategy:
    1. System prompt (cached) - stays same
    2. Additional files/schemas (cached) - stay same
    3. Transcription (cached) - SAME for all prompts on this call
    4. User instructions (not cached) - may vary per prompt
    5. Previous outputs (not cached) - vary per prompt
    """
    retry_count = 0

    while retry_count <= max_retries:
        try:
            # Build system content with caching
            system_content = []

            if use_caching:
                # Cacheable: System prompt
                system_content.append({
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"}
                })
            else:
                # No caching - simple string
                system_content = system_prompt

            # Build user content with proper caching structure
            user_content = []

            # 1. Add additional files (cacheable only if use_caching is True)
            if additional_files_content:
                for file_info in additional_files_content:
                    file_block = {
                        "type": "text",
                        "text": f"=== {file_info['name']} ===\n{file_info['content']}"
                    }
                    if use_caching:
                        file_block["cache_control"] = {"type": "ephemeral"}
                    user_content.append(file_block)

            # 2. Add transcription (cacheable only if use_caching and cache_transcription are True)
            if transcription:
                transcription_block = {
                    "type": "text",
                    "text": f"=== CALL TRANSCRIPTION ===\n{transcription}"
                }
                if use_caching and cache_transcription:
                    transcription_block["cache_control"] = {"type": "ephemeral"}
                user_content.append(transcription_block)

            # 3. Add the actual user prompt (not cached - varies per prompt)
            user_content.append({
                "type": "text",
                "text": user_prompt
            })

            # Prepare request body
            request_body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "temperature": temperature,
                "top_p": top_p,
                "messages": [
                    {
                        "role": "user",
                        "content": user_content
                    }
                ]
            }

            # Only include system if we have content
            if system_content:
                request_body["system"] = system_content

            # Make the API call
            response = bedrock_runtime.invoke_model(
                modelId=model_id,
                body=json.dumps(request_body)
            )

            # Parse response
            response_body = json.loads(response['body'].read())

            # Extract text from response
            output_text = ""
            if 'content' in response_body:
                for content_block in response_body['content']:
                    if content_block['type'] == 'text':
                        output_text += content_block['text']

            # Extract usage
            usage = response_body.get('usage', {})

            return {
                'success': True,
                'output': extract_json_from_text(output_text),
                'usage': usage,
                'retries': retry_count
            }

        except Exception as e:
            error_name = type(e).__name__
            print(f"Attempt {retry_count + 1} failed with {error_name}: {str(e)}")

            if retry_count >= max_retries:
                error_msg = f"Bedrock invocation failed after {max_retries} retries: {error_name} - {str(e)}"
                print(f"CRITICAL ERROR: {error_msg}")
                raise Exception(error_msg)

            print(f"Retrying in {retry_delay} seconds...")
            time.sleep(retry_delay)
            retry_count += 1


def process_sequential_prompts(
    transcription: str,
    bucket: str,
    filename: str,
    prompt_config: Dict
) -> Dict:
    """
    Process transcription through sequential AI prompts with caching and chaining.

    Args:
        transcription: The transcription text to analyze
        bucket: S3 bucket name
        filename: Original filename
        prompt_config: Configuration for prompts

    Returns:
        Dictionary containing results from all prompts
    """
    configurations = prompt_config['configurations']
    global_settings = prompt_config.get('global_settings', {})
    max_retries = global_settings.get('max_retries', 5)
    retry_delay = global_settings.get('retry_delay_seconds', 30)

    results = {
        'filename': filename,
        'timestamp': datetime.datetime.now().isoformat(),
        'prompts': {}
    }

    # Store previous outputs for chaining
    previous_outputs = {}

    for idx, config in enumerate(configurations, 1):
        prompt_name = config['prompt_name']
        print(f"\n{'='*60}")
        print(f"Processing prompt {idx}/{len(configurations)}: {prompt_name}")
        print(f"{'='*60}")

        # Load system prompt
        system_prompt = load_file_from_s3(
            bucket,
            f"ConfigFiles/{config['system_prompt_file']}"
        )

        # Load user prompt
        user_prompt = load_file_from_s3(
            bucket,
            f"ConfigFiles/{config['user_prompt_file']}"
        )

        # Load additional files (schemas, examples, etc.)
        additional_files = []
        if config.get('additional_files'):
            for file_path in config['additional_files']:
                content = load_file_from_s3(bucket, f"ConfigFiles/{file_path}")
                if content:
                    additional_files.append({
                        'name': file_path,
                        'content': content
                    })

        # Handle json_extraction_mapping (selective field extraction)
        json_extraction_mapping = config.get('json_extraction_mapping')
        if json_extraction_mapping:
            user_prompt = replace_json_extraction_tags(user_prompt, previous_outputs, json_extraction_mapping)
            print(f"Applied JSON extraction mapping with {len(json_extraction_mapping)} replacements")

        # Handle use_previous_output_as (full output insertion)
        if config.get('use_previous_output_as'):
            prev_output_name = config['use_previous_output_as']
            if prev_output_name in previous_outputs:
                prev_output_json = json.dumps(
                    previous_outputs[prev_output_name],
                    ensure_ascii=False,
                    indent=2
                )
                # Add as a labeled section in user prompt
                user_prompt = f"=== PREVIOUS ANALYSIS: {prev_output_name} ===\n{prev_output_json}\n\n" + user_prompt
                print(f"Added previous output from: {prev_output_name}")

        # Invoke Bedrock with retry logic (will raise exception on failure)
        response = invoke_bedrock_with_retry(
            prompt_name=prompt_name,
            model_id=config['model_id'],
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=config.get('temperature', 0.1),
            top_p=config.get('top_p', 1.0),
            max_tokens=config.get('max_tokens', 4096),
            use_caching=config.get('use_caching', False),
            additional_files_content=additional_files,
            transcription=transcription,
            cache_transcription=config.get('use_caching', False),
            max_retries=max_retries,
            retry_delay=retry_delay
        )

        # Parse JSON output
        try:
            output_json = json.loads(response['output'])
            results['prompts'][prompt_name] = {
                "output": output_json,
                "usage": response['usage'],
                "retries": response.get('retries', 0)
            }
            previous_outputs[prompt_name] = output_json

            # Log usage stats
            usage = response['usage']
            print(f"  Input tokens: {usage.get('input_tokens', 0):,}")
            print(f"  Output tokens: {usage.get('output_tokens', 0):,}")

            if config.get('use_caching', False):
                cache_read = usage.get('cache_read_input_tokens', 0)
                cache_creation = usage.get('cache_creation_input_tokens', 0)

                if cache_creation > 0:
                    print(f"  Cache creation: {cache_creation:,} tokens")
                if cache_read > 0:
                    print(f"  Cache read: {cache_read:,} tokens")

            if response.get('retries', 0) > 0:
                print(f"  Succeeded after {response['retries']} retries")

            # Check if first prompt returned valid=False
            if idx == 1 and isinstance(output_json, dict) and 'valid' in output_json:
                if not output_json.get('valid', True):
                    print(f"First prompt returned valid=False. Stopping analysis.")
                    break

        except json.JSONDecodeError as e:
            error_msg = f"Failed to parse JSON output for {prompt_name}: {e}"
            print(f"CRITICAL ERROR: {error_msg}")
            print(f"Raw output preview: {response['output'][:500]}...")
            raise Exception(error_msg)

    # Consolidate token usage statistics
    usage_summary = {
        'by_prompt': {},
        'totals': {
            'input_tokens': 0,
            'output_tokens': 0,
            'cache_read_input_tokens': 0,
            'cache_creation_input_tokens': 0
        }
    }
    
    for prompt_name, prompt_result in results['prompts'].items():
        if 'usage' in prompt_result:
            usage = prompt_result['usage']
            usage_summary['by_prompt'][prompt_name] = usage
            
            # Sum up totals
            usage_summary['totals']['input_tokens'] += usage.get('input_tokens', 0)
            usage_summary['totals']['output_tokens'] += usage.get('output_tokens', 0)
            usage_summary['totals']['cache_read_input_tokens'] += usage.get('cache_read_input_tokens', 0)
            usage_summary['totals']['cache_creation_input_tokens'] += usage.get('cache_creation_input_tokens', 0)
    
    results['usage_summary'] = usage_summary

    return results


def extract_transcription_from_json(transcript_json: Dict) -> str:
    """
    Extract formatted transcription text from AWS Transcribe JSON output.
    
    Args:
        transcript_json: Parsed JSON from AWS Transcribe
        
    Returns:
        Formatted transcription text with speaker labels
    """
    items = transcript_json['results']['items']
    current_speaker = items[0].get('speaker_label', 'Speaker_0')
    transcription_text = f"{current_speaker}: "
    
    for item in items:
        if 'speaker_label' in item and item['speaker_label'] != current_speaker:
            current_speaker = item['speaker_label']
            transcription_text += "\n" + f"{current_speaker}: " + item['alternatives'][0]['content']
        else:
            transcription_text += " " + item['alternatives'][0]['content']
    
    return transcription_text


def handle_transcription_event(event, bucket) -> Tuple[str, str, str, str, str]:
    """
    Handle EventBridge event from AWS Transcribe completion.
    
    Returns:
        Tuple of (transcription_text, bucket, filename, transcription_json_content, transcription_json_s3_key)
    """
    job_name = event['detail']['TranscriptionJobName']
    job = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
    print(f"Processing transcription job: {job_name}")

    s3_key = job['TranscriptionJob']['Media']['MediaFileUri']
    s3_url = job['TranscriptionJob']['Transcript']['TranscriptFileUri']
    mediafileiurl = job['TranscriptionJob']['Media']['MediaFileUri']

    # Delete transcription job
    transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)

    # Get the Transcription JSON from S3
    o = urlparse(s3_url, allow_fragments=False)
    s3WorkString = o.path[1:]
    s3WorkList = s3WorkString.split('/', 1)
    print(f's3WorkList - {s3WorkList}')
    transcribe_bucket = s3WorkList[0]
    transcription_json_key = s3WorkList[1]
    
    response = s3_client.get_object(Bucket=transcribe_bucket, Key=transcription_json_key)
    transcription_json_content = response["Body"].read().decode('utf-8')
    transcript = json.loads(transcription_json_content)
    
    print(f'Transcription file bucket - {transcribe_bucket}')
    print(f'Transcription file key - {transcription_json_key}')

    # Extract formatted transcription text
    transcription_text = extract_transcription_from_json(transcript)
    print("Created formatted transcript")

    # Extract filename from media URI
    filename = os.path.basename(urlparse(s3_key, allow_fragments=False).path)

    # Mark original audio file for deletion
    audio_to_delete = {
        'bucket': urlparse(mediafileiurl, allow_fragments=False).netloc,
        'key': urlparse(mediafileiurl, allow_fragments=False).path.lstrip('/')
    }

    return (
        transcription_text, 
        transcribe_bucket, 
        filename, 
        transcription_json_content,
        transcription_json_key,
        audio_to_delete
    )


def handle_direct_text_event(event) -> Tuple[str, str, str, str, str]:
    """
    Handle direct S3 event from text/JSON file upload.
    
    Returns:
        Tuple of (transcription_text, bucket, filename, file_extension, source_key)
    """
    record = event['Records'][0]
    bucket = record['s3']['bucket']['name']
    source_key = record['s3']['object']['key']

    print(f"Processing direct file: {source_key}")

    # Get file extension
    filename = os.path.basename(source_key)
    file_extension = os.path.splitext(filename)[1].lower()

    response = s3_client.get_object(Bucket=bucket, Key=source_key)
    content = response["Body"].read().decode('utf-8')

    if file_extension == '.json':
        # Parse JSON and extract transcription
        print("Detected JSON file - extracting transcription")
        try:
            transcript = json.loads(content)
            transcription_text = extract_transcription_from_json(transcript)
            return transcription_text, bucket, filename, file_extension, source_key, content
        except Exception as e:
            print(f"Error parsing JSON transcription: {e}")
            # Fallback to using raw content
            return content, bucket, filename, file_extension, source_key, None
    else:
        # Plain text file
        print("Detected text file")
        return content, bucket, filename, file_extension, source_key, None


def lambda_handler(event, context):
    """
    Main Lambda handler for processing transcriptions through sequential AI prompts.

    Supports three input types:
    1. EventBridge event from AWS Transcribe completion
    2. S3 event from text file upload
    3. S3 event from JSON transcription file upload
    
    File handling logic:
    - Transcription event: Save transcription JSON + text, save summary, delete audio
    - Text file trigger: Save summary, delete source text file
    - JSON file trigger: Save transcription text, save summary, delete source JSON
    """
    print("Lambda invoked with event:")
    print(json.dumps(event))

    try:
        event_type = None
        audio_to_delete = None
        transcription_json_content = None
        source_file_to_delete = None
        file_extension = None
        
        # Determine event type and extract transcription
        if event.get('detail', {}).get('TranscriptionJobName'):
            # EventBridge event from Transcribe
            event_type = 'transcription'
            (transcription_text, bucket, filename, 
             transcription_json_content, transcription_json_key,
             audio_to_delete) = handle_transcription_event(event, None)
        else:
            # Direct S3 event
            (transcription_text, bucket, filename, 
             file_extension, source_key, transcription_json_content) = handle_direct_text_event(event)
            
            if file_extension == '.json':
                event_type = 's3_json'
            else:
                event_type = 's3_text'
            
            source_file_to_delete = {'bucket': bucket, 'key': source_key}

        print(f"Event type: {event_type}")

        # Load prompt configuration
        prompt_config = load_prompt_configuration(bucket)
        print(f"Loaded configuration with {len(prompt_config['configurations'])} prompts")

        # Process through sequential prompts
        results = process_sequential_prompts(
            transcription=transcription_text,
            bucket=bucket,
            filename=filename,
            prompt_config=prompt_config
        )

        # Save results to Banking/Summary folder
        base_filename = os.path.splitext(filename)[0]
        summary_key = f"Banking/Summary/{base_filename}_analysis.json"
        s3_client.put_object(
            Bucket=bucket,
            Key=summary_key,
            Body=json.dumps(results, ensure_ascii=False, indent=2).encode('utf-8')
        )
        print(f"Summary saved to: {summary_key}")

        # Handle file operations based on event type
        if event_type == 'transcription':
            # Save transcription JSON to Banking/transcription folder
            transcription_json_save_key = f"Banking/transcription/{base_filename}.json"
            s3_client.put_object(
                Bucket=bucket,
                Key=transcription_json_save_key,
                Body=transcription_json_content.encode('utf-8')
            )
            print(f"Transcription JSON saved to: {transcription_json_save_key}")
            
            # Save formatted transcription text
            transcription_text_key = f"Banking/transcription/{base_filename}.txt"
            s3_client.put_object(
                Bucket=bucket,
                Key=transcription_text_key,
                Body=transcription_text.encode('utf-8')
            )
            print(f"Transcription text saved to: {transcription_text_key}")
            
            # Delete original transcription JSON file from transcripts/ folder
            s3_client.delete_object(
                Bucket=bucket,
                Key=transcription_json_key
            )
            print(f"Deleted original transcription JSON: s3://{bucket}/{transcription_json_key}")
            
            # Delete original audio file
            s3_client.delete_object(
                Bucket=audio_to_delete['bucket'],
                Key=audio_to_delete['key']
            )
            print(f"Deleted audio file: s3://{audio_to_delete['bucket']}/{audio_to_delete['key']}")
            
        elif event_type == 's3_json':
            # Save extracted transcription text to Banking/transcription folder
            transcription_text_key = f"Banking/transcription/{base_filename}.txt"
            s3_client.put_object(
                Bucket=bucket,
                Key=transcription_text_key,
                Body=transcription_text.encode('utf-8')
            )
            print(f"Transcription text saved to: {transcription_text_key}")
            
            # Delete original JSON file
            s3_client.delete_object(
                Bucket=source_file_to_delete['bucket'],
                Key=source_file_to_delete['key']
            )
            print(f"Deleted source JSON: s3://{source_file_to_delete['bucket']}/{source_file_to_delete['key']}")
            
        elif event_type == 's3_text':
            # Delete original text file
            s3_client.delete_object(
                Bucket=source_file_to_delete['bucket'],
                Key=source_file_to_delete['key']
            )
            print(f"Deleted source text: s3://{source_file_to_delete['bucket']}/{source_file_to_delete['key']}")

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Analysis completed successfully',
                'event_type': event_type,
                'summary_file': summary_key,
                'prompts_processed': len(results.get('prompts', {}))
            })
        }

    except Exception as e:
        print(f"Error in lambda_handler: {e}")
        import traceback
        print(traceback.format_exc())
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Analysis failed'
            })
        }
