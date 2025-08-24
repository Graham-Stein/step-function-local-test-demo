#!/usr/bin/env python3

import os
import sys

import aws_cdk as cdk
from aws_cdk import App

from infra.config.config import read_config
from infra.step_function_demo_stack import StepFunctionDemoStack

STACK_NAME_PREFIX = "step-function-demo-stack"


def deploy_cdk(app_config):
    app = App()

    print(f"Config: {app_config}")

    environment = cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT", app_config.account_id),
        region=os.getenv("CDK_DEFAULT_REGION", app_config.region),
    )

    construct_id = f"{STACK_NAME_PREFIX}-{app_config.environment}"

    # Create the DMS stack
    # Permission boundary will be handled inside the stack
    StepFunctionDemoStack(
        app,
        _id=construct_id,
        config=app_config,
        env=environment,
    )

    # Create DMS stack cloudformation
    return app.synth()


if __name__ == "__main__":
    # Print environment variables that might be relevant
    env_vars_to_check = [
        "DEPLOY_ENV",
        "CDK_DEFAULT_ACCOUNT",
        "CDK_DEFAULT_REGION",
        "AWS_REGION",
    ]
    for var in env_vars_to_check:
        print(f"Environment variable {var}: {os.getenv(var, 'NOT SET')}")

    aws_environment = sys.argv[1]

    # Load configuration
    try:
        # Check if we're using a test config path
        test_config_path = os.getenv("TEST_CONFIG_PATH")
        if test_config_path:
            config = read_config(test_config_path)
            print(f"✓ Using test config: {test_config_path}")
        else:
            config_file_path = f"infra/config/{aws_environment}.yaml"
            config = read_config(config_file_path)
            print(f"✓ Successfully loaded config for environment: {aws_environment}")
        print(f"Config details: {config}")
    except Exception as e:
        print(f"✗ Failed to load config for environment '{aws_environment}': {e}")
        raise

    deploy_cdk(config)
