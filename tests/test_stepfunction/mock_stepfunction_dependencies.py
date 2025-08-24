# https://docs.aws.amazon.com/step-functions/latest/dg/sfn-local-test-sm-exec.html
# https://jeromevdl.medium.com/local-testing-of-cdk-defined-step-functions-state-machine-20759ad3c2a6

import json

MOCK_CONFIG = {
    "StateMachines": {
        "StepFunctionDemo": {
            "TestCases": {"SuccessCase": {"InvokeDoWorkLambda": "DoWorkLambdaSuccess"}}
        }
    },
    "MockedResponses": {
        "DoWorkLambdaSuccess": {
            "0": {
                "Return": {
                    "statusCode": 200,
                    "Payload": {
                        "statusCode": 200,
                        "body": json.dumps({"message": "Work completed successfully"}),
                    },
                },
            }
        },
        "DoWorkLambdaFailure": {
            "0": {
                "Return": {
                    "statusCode": 200,
                    "Payload": {
                        "statusCode": 500,
                        "body": json.dumps({"message": "Work failed"}),
                    },
                }
            }
        },
    },
}
