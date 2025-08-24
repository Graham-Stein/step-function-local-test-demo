import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
    aws_iam as iam,
)
from constructs import Construct

from infra.config.config import Config
from infra.lambda_role_construct import LambdaRole


class StepFunctionDemoStack(Stack):
    def __init__(self, scope: Construct, _id: str, config: Config, **kwargs):
        super().__init__(scope, _id, **kwargs)

        step_function_role = iam.Role(
            self,
            "StepFunctionRole",
            role_name=f"StepFunctionRole-{config.environment}",
            assumed_by=iam.ServicePrincipal("states.amazonaws.com"),
            inline_policies={
                "StepFunctionPolicy": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            actions=["lambda:InvokeFunction"], resources=["*"]
                        )
                    ]
                )
            },
        )

        # Choice state based on response
        choice = sfn.Choice(self, "CheckResponse")
        success = sfn.Succeed(self, "Success")
        failure = sfn.Fail(self, "Failure")

        roles = LambdaRole(self, "LambdaRoles")
        # Lambda to do work
        do_work_lambda = _lambda.Function(
            self,
            "DoWorkLambda",
            runtime=_lambda.Runtime.PYTHON_3_9,
            handler="do_work.handler",
            code=_lambda.Code.from_asset("infra/lambda"),
            role=roles.do_work_lambda_role,
        )
        # Step Function Task to invoke do_work_lambda
        do_work_task = tasks.LambdaInvoke(
            self,
            "InvokeDoWorkLambda",
            lambda_function=do_work_lambda,
            output_path="$.Payload",
        )

        definition = do_work_task.next(
            choice.when(
                sfn.Condition.number_equals("$.statusCode", 200), success
            ).otherwise(failure)
        )

        # Step Function State Machine
        state_machine = sfn.StateMachine(
            self,
            "StepFunctionDemo",
            definition=definition,
            role=step_function_role,
        )

        roles.start_lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=["states:StartExecution"],
                resources=[state_machine.state_machine_arn],
            )
        )

        # Lambda to start the Step Function
        start_lambda = _lambda.Function(
            self,
            "StartStepFunctionLambda",
            runtime=_lambda.Runtime.PYTHON_3_9,
            handler="start_step_function.handler",
            code=_lambda.Code.from_asset("infra/lambda"),
            role=roles.start_lambda_role,
        )

        do_work_task.lambda_function = do_work_lambda

        # Grant start_lambda permission to start the state machine
        state_machine.grant_start_execution(start_lambda)
