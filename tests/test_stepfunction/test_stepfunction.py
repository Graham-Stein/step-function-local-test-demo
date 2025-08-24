import json


def test_step_function(stepfunctions_executor, sample_input_data):
    # Start the Step Function execution with sample input data
    execution_arn = stepfunctions_executor.execute(
        test_case="SuccessCase", input_data=sample_input_data
    )

    # Wait for the execution to complete and get the result
    result = stepfunctions_executor.wait_for_execution(execution_arn)

    # Assert the execution was successful
    assert result["status"] == "SUCCEEDED"

    # Assert the output contains expected data
    output = json.loads(result["output"])
    print(output)
    assert output["statusCode"] == 200
    assert "message" in output["body"]
    body = json.loads(output["body"])
    assert body["message"] == "Work completed successfully"
