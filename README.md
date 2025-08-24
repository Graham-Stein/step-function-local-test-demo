# Local testing of Step Functions

## Run Step Functions test locally

### Prerequisites

Install `cdk-asl-extractor`

[cdk-asl-extractor](https://github.com/nathanagez/aws-cdk-state-machine-asl)

```bash
npm install -g cdk-asl-extractor
```

Run 

```bash
uv run task test_stepfunction
```
This will run the test setup defined in `tests/test_stepfunction/conftest.py`:
- Synthesize the CloudFormation template
- Extract the ASL definition of the Step Functions state machine
- Run the Step Functions state machine locally using `stepfunctions-local` (pulling the Docker image if not already available)

Then:
- Execute the state machine test defined in `step_function_test.py`

## Generate CFN Diagram (to visualize the stack)

You can generate a CloudFormation diagram of your Step Functions state machine using the following command:

Install `cfn-diagram` if you haven't already:

[cfn-diagram](https://www.npmjs.com/package/@mhlabs/cfn-diagram)

```bash
npm i -g @mhlabs/cfn-diagram
```

```bash
uv run task synth
```

Draw.io

```bash

cfn-dia draw.io -t cdk.out/step-function-demo-stack-dev.template.json -o step-function-diagram.drawio -c
```

HTML

```bash

cfn-dia html -t cdk.out/step-function-demo-stack-dev.template.json
```