import json
import boto3
import os
from typing import Dict, Any, List

# Knowledge Base configuration - should be set via environment variables
# Updated to trigger custom resource update
KNOWLEDGE_BASE_ID = os.environ.get('KNOWLEDGE_BASE_ID', 'PersonalizationKB-dev')

def query_knowledge_base(query: str, max_results: int = 5) -> List[Dict]:
    """Query Bedrock Knowledge Base using hybrid vector search without metadata filtering."""
    try:
        client = boto3.client('bedrock-agent-runtime')

        response = client.retrieve(
            knowledgeBaseId=KNOWLEDGE_BASE_ID,
            retrievalQuery={'text': query},
            retrievalConfiguration={
                'vectorSearchConfiguration': {
                    'numberOfResults': max_results,
                    'overrideSearchType': 'HYBRID'
                }
            }
        )

        return response.get('retrievalResults', [])
    except Exception as e:
        print(f"Knowledge Base query error: {str(e)}")
        return []

def get_browsing_behavior(query: str, limit: int = 5) -> str:
    """Retrieve HR policy documentation from Knowledge Base (tool name preserved for compatibility)."""
    results = query_knowledge_base(query, limit)

    if not results:
        return f"No HR policy information found for query: '{query}'"

    policy_text = f"HR Policy Search Results for '{query}':\n\n"

    for i, result in enumerate(results, 1):
        content = result.get('content', {}).get('text', 'No content available')
        score = result.get('score', 0)
        metadata = result.get('metadata', {})
        policy_category = metadata.get('policy_category', '')

        header = f"Result {i}"
        if policy_category:
            header += f" [{policy_category}]"

        policy_text += f"--- {header} (Relevance: {score:.3f}) ---\n"
        policy_text += f"{content}\n\n"

    return policy_text.strip()

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """Lambda handler for browsing Knowledge Base tools."""
    try:
        # REQUIRED: Get tool name from AgentCore context and strip prefix
        if not context or not hasattr(context, 'client_context') or not context.client_context or not hasattr(context.client_context, 'custom'):
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'No tool name provided in context'})
            }

        full_tool_name = context.client_context.custom.get('bedrockAgentCoreToolName')
        if not full_tool_name:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'No tool name provided in context'})
            }

        # REQUIRED: Strip the prefix (e.g., "browsing-kb___get_browsing_behavior" -> "get_browsing_behavior")
        tool_name = full_tool_name.split('___')[-1] if '___' in full_tool_name else full_tool_name

        # Extract parameters from event
        query = event.get('query', '')
        limit = event.get('limit', 5)

        # Route to appropriate tool
        if tool_name == 'get_browsing_behavior':
            result = get_browsing_behavior(query, limit)
        else:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': f'Unknown tool: {tool_name} (full: {full_tool_name})'})
            }

        return {
            'statusCode': 200,
            'body': json.dumps({'result': result})
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
