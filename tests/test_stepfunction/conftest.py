"""

Inspired by https://jeromevdl.medium.com/local-testing-of-cdk-defined-step-functions-state-machine-20759ad3c2a6
Additional references:
https://docs.aws.amazon.com/step-functions/latest/dg/concepts-amazon-states-language.html
https://docs.aws.amazon.com/step-functions/latest/dg/sfn-local.html#docker-credentials
https://docs.aws.amazon.com/step-functions/latest/dg/sfn-local-test-sm-exec.html
Setup
- Docker container - amazon/aws-stepfunctions-local (pull if not exists locally)
- CDK Synth
- ASL from CDK state machine definition
- Handle mock response setup for stepfunction tests
- Start container including mock config
- Create state machine
- Provide fixture with StepFunctionsExecutor that has methods:
  - execute
  - wait_for_execution
"""

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, Generator

import boto3
import docker
import pytest
import yaml
from docker.client import DockerClient
from docker.models.containers import Container
from yaml_reader import read_yaml

from app import STACK_NAME_PREFIX
from tests.test_stepfunction.mock_stepfunction_dependencies import MOCK_CONFIG

# Configuration
STEPFUNCTIONS_PORT = 8083
CONTAINER_NAME = "stepfunctions-local-test"
DOCKER_IMAGE = "amazon/aws-stepfunctions-local"
ENDPOINT_URL = f"http://localhost:{STEPFUNCTIONS_PORT}"
ENVIRONMENT = "dev"
ACCOUNT_ID = "123456789012"  # Default dummy account ID for local testing
REGION = "us-east-1"
MOCK_CONFIG_FILE_PATH = "/home/StepFunctionsLocal/MockConfigFile.json"
STATE_MACHINE_NAME = "StepFunctionDemo"


@pytest.fixture(scope="session")
def docker_client():
    try:
        client = docker.from_env()
        version = client.version()
        print(
            f"✓ Default connection works - API Version: {version.get('ApiVersion', 'Unknown')}"
        )
        return client
    except Exception as e:
        print(f"✗ Default connection failed: {e}")
        try:
            path = f'unix://{os.path.expanduser("~/.docker/run/docker.sock")}'
            client = docker.DockerClient(base_url=path)
            version = client.version()
            print(
                f"✓ Connected via {path} - API Version: {version.get('ApiVersion', 'Unknown')}"
            )
            return client
        except Exception as e:
            print(f"✗ Failed to connect via {path}: {e}")
        raise ConnectionError(
            "No working Docker connection found! "
            "Please ensure Docker is running and accessible. "
            "Try: 'docker info' to test your Docker installation."
        )


@pytest.fixture(scope="session")
def project_root():
    """Get the project root directory."""
    return Path.cwd()


@pytest.fixture(scope="session")
def cdk_synth(project_root):
    """Synthesize CDK stack to generate CloudFormation template."""
    print("Synthesizing CDK stack...")
    try:
        # Read the original config using custom reader
        original_config_path = str(Path(project_root) / "infra/config/dev.yaml")
        config_data = read_yaml(original_config_path)

        # # Modify the values for testing - example of how to adjust config in the test without changing original file
        # if "sfn" not in config_data:
        #     config_data["sfn"] = {}
        # # Set values here to override config for local testing
        # config_data["sfn"]["task_start_wait_seconds"] = 1
        # config_data["sfn"]["task_complete_wait_seconds"] = 1

        # Create temporary config file (using standard YAML since we've resolved the custom tags)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as temp_file:
            yaml.dump(config_data, temp_file, default_flow_style=False)
            temp_config_path = temp_file.name

        # Set environment variable to use temp config
        test_env = os.environ.copy()
        test_env["TEST_CONFIG_PATH"] = temp_config_path

        result = subprocess.run(
            ["uv", "run", "task", "synth"],
            cwd=project_root,
            capture_output=True,
            text=True,
            env=test_env,
        )

        if result.returncode != 0:
            pytest.fail(f"CDK synth failed: {result.stderr}")
        return result
    finally:
        # Clean up temp file
        os.unlink(temp_config_path)


@pytest.fixture(scope="session")
def asl_definition(project_root, cdk_synth):
    """Extract ASL definition from CDK output."""
    template_path = project_root / "cdk.out" / f"{STACK_NAME_PREFIX}-{ENVIRONMENT}.template.json"

    if not template_path.exists():
        pytest.fail(f"CDK template not found at {template_path}")

    print("Extracting ASL definition...")
    # https://github.com/nathanagez/aws-cdk-state-machine-asl
    result = subprocess.run(
        ["cdk-asl-extractor", str(template_path)],
        cwd=project_root,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        pytest.fail(f"ASL extraction failed: {result.stderr}")

    # Assuming the extractor creates asl-0.json (the first State Machine, zero indexed - others would be asl-1.json, etc.)
    asl_file = project_root / "asl-0.json"
    if not asl_file.exists():
        pytest.fail("ASL definition file not created")

    with open(asl_file, "r") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def mock_config_file(project_root):
    """
    Create mock configuration file for Step Functions Local.
    Use config from tests/unit/test_stepfunction/mock_stepfunction_dependencies.py
    """
    mock_file = project_root / "tests/test_stepfunction/MockConfigFile.json"
    with open(mock_file, "w") as f:
        json.dump(MOCK_CONFIG, f, indent=2)

    yield mock_file

    # Cleanup
    if mock_file.exists():
        mock_file.unlink()


@pytest.fixture(scope="session")
def stepfunctions_container(
    docker_client: DockerClient, mock_config_file: Path
) -> Generator[bytes | Container, Any, None]:
    """Start Step Functions Local container with port-based readiness check."""
    import socket

    def is_port_open(host, port, timeout=1):
        """Check if a port is open."""
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False

    print("Pulling Step Functions Local Docker image...")
    try:
        docker_client.images.pull(DOCKER_IMAGE)
    except Exception as e:
        pytest.fail(f"Failed to pull Docker image: {e}")

    # Stop any existing container
    try:
        existing_container = docker_client.containers.get(CONTAINER_NAME)
        existing_container.stop()
        existing_container.remove()
    except docker.errors.NotFound:
        pass

    print("Starting Step Functions Local container...")
    # Use the proper Docker SDK format
    container = docker_client.containers.run(
        image=DOCKER_IMAGE,
        name=CONTAINER_NAME,
        ports={"8083/tcp": STEPFUNCTIONS_PORT},
        volumes=[
            f"{mock_config_file.absolute()}:{MOCK_CONFIG_FILE_PATH}:ro"
        ],
        environment=[f"SFN_MOCK_CONFIG={MOCK_CONFIG_FILE_PATH}"],
        detach=True,
        remove=True,
    )

    # Wait for port to be available
    print(f"Waiting for port {STEPFUNCTIONS_PORT} to be available...")
    max_retries = 60

    for i in range(max_retries):
        try:
            container.reload()
            if container.status != "running":
                logs = container.logs().decode("utf-8")
                print(f"Container stopped. Logs:\n{logs}")
                pytest.fail("Step Functions Local container stopped")

            if is_port_open("localhost", STEPFUNCTIONS_PORT):
                print(f"Port {STEPFUNCTIONS_PORT} is now available!")
                # Give it a bit more time to fully initialize the service
                time.sleep(3)
                break

        except Exception as e:
            if i % 15 == 0:  # Log every 15 seconds
                print(f"Still waiting for port {STEPFUNCTIONS_PORT}... ({e})")

        time.sleep(1)
    else:
        logs = container.logs().decode("utf-8")
        print(f"Timeout waiting for port. Container logs:\n{logs}")
        container.stop()
        pytest.fail(
            f"Port {STEPFUNCTIONS_PORT} did not become available within timeout"
        )

    print("Step Functions Local is ready!")
    yield container

    # Cleanup
    print("Stopping Step Functions Local container...")
    try:
        container.stop()
    except Exception as e:
        print(f"Error stopping container: {e}")


@pytest.fixture(scope="session")
def stepfunctions_client(stepfunctions_container):
    """Create Step Functions client for local testing."""
    return boto3.client(
        "stepfunctions",
        endpoint_url=ENDPOINT_URL,
        region_name=REGION,
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )


@pytest.fixture(scope="session")
def state_machine_arn(stepfunctions_client, asl_definition):
    """Create the state machine in Step Functions Local."""
    print("Creating state machine...")

    response = stepfunctions_client.create_state_machine(
        name=STATE_MACHINE_NAME,
        definition=json.dumps(asl_definition),
        roleArn=f"arn:aws:iam::{ACCOUNT_ID}:role/DummyRole",
    )

    arn = response["stateMachineArn"]
    yield arn

    # Cleanup - delete state machine
    try:
        stepfunctions_client.delete_state_machine(stateMachineArn=arn)
    except Exception:
        pass  # Container will be destroyed anyway


@pytest.fixture
def stepfunctions_executor(stepfunctions_client, state_machine_arn):
    """Fixture that provides a helper for executing state machines."""

    class StepFunctionsExecutor:
        def __init__(self, client, base_arn):
            self.client = client
            self.base_arn = base_arn

        def execute(self, test_case: str = None, input_data: Dict[str, Any] = None):
            """Execute the state machine with optional test case and input."""
            arn = self.base_arn
            if test_case:
                arn = f"{self.base_arn}#{test_case}"

            input_json = json.dumps(input_data or {})

            response = self.client.start_execution(
                stateMachineArn=arn, input=input_json
            )

            return response["executionArn"]

        def wait_for_execution(self, execution_arn: str, timeout: int = 30):
            """Wait for execution to complete and return the result."""
            start_time = time.time()

            while time.time() - start_time < timeout:
                response = self.client.describe_execution(executionArn=execution_arn)
                status = response["status"]

                if status in ["SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED"]:
                    return response

                time.sleep(0.5)

            raise TimeoutError(f"Execution did not complete within {timeout} seconds")

    return StepFunctionsExecutor(stepfunctions_client, state_machine_arn)


# Optional: Add a fixture for common test data
@pytest.fixture
def sample_input_data():
    """Sample input data for state machine executions."""
    return {"name": "batman"}
