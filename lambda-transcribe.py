import boto3
import uuid
import json
import os
import re

s3 = boto3.resource('s3')
s3_client = boto3.client('s3')
lambda_tmp_dir = '/tmp'  # Use /tmp for temporary files


def lambda_handler(event, context):
    """
    Lambda handler for transcription initiation.
    Triggered by S3 upload to Banking/recordings/ folder.
    Supports audio files and direct text/JSON files.
    """
    print(event)
    record = event['Records'][0]
    s3bucket = record['s3']['bucket']['name']
    s3object = record['s3']['object']['key']
    print(f'origin bucket - {s3bucket}')
    print(f'origin object key - {s3object}')

    # Check if file is text or JSON - pass through to summarize lambda directly
    s3object_lower = s3object.lower()
    if s3object_lower.endswith(('.txt', '.json')):
        print(f'File is text/JSON - will be processed directly by summarize lambda')
        # Summarize lambda will be triggered by S3 event
        return {
            'statusCode': 200,
            'body': json.dumps('Text/JSON file uploaded - will trigger summarize lambda')
        }

    # Process audio files for transcription
    s3Path = f's3://{s3bucket}/{s3object}'
    # Sanitize filename for transcription job name
    s3object_sanitized = re.sub(r'[^0-9a-zA-Z._-]', '_', s3object)
    jobName = f'{s3object_sanitized}--{str(uuid.uuid4())}'

    # All outputs go to Banking/transcripts/
    outputKey = f'Banking/transcripts/{s3object_sanitized}-transcript.json'
    print(f'transcription outputkey - {outputKey}')

    client = boto3.client('transcribe')

    response = client.start_transcription_job(
        TranscriptionJobName=jobName,
        LanguageCode=os.environ.get('AUDIO_LANGUAGE', 'he-IL'),
        Media={'MediaFileUri': s3Path},
        OutputBucketName=s3bucket,
        OutputKey=outputKey,
        Settings={
            'ShowSpeakerLabels': True,
            'MaxSpeakerLabels': 20,
        }
    )

    return {
        'TranscriptionJobName': response['TranscriptionJob']['TranscriptionJobName']
    }
