import json
import boto3

# Initialize the Step Functions client
stepfunctions = boto3.client("stepfunctions")


def handler(event, context):
    # Replace with your Step Function ARN
    state_machine_arn = "arn:aws:states:region:account-id:stateMachine:StepFunctionDemo"

    try:
        # Start the Step Function execution
        response = stepfunctions.start_execution(
            stateMachineArn=state_machine_arn,
            input=json.dumps(event),  # Pass the event as input to the Step Function
        )
        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": "Step Function started successfully",
                    "executionArn": response["executionArn"],
                }
            ),
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps(
                {"message": "Failed to start Step Function", "error": str(e)}
            ),
        }
