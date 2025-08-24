import json


def handler(event, context):
    try:
        # Simulate some work
        result = {"message": "Work completed successfully", "data": {"key": "value"}}
        return {"statusCode": 200, "body": json.dumps(result)}
    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"message": "Work failed", "error": str(e)}),
        }
