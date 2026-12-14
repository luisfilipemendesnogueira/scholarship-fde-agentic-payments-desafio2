"""Persistência das tarefas e dos orçamentos do buyer."""

from aws_cdk import (
    CfnOutput,
    DefaultStackSynthesizer,
    Environment,
    RemovalPolicy,
    Stack,
)
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct


class TarefasStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        env: Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            env=env,
            synthesizer=DefaultStackSynthesizer(qualifier="luisfn001"),
        )

        self.tabela = dynamodb.Table(
            self,
            "Tarefas",
            table_name="luis-filipe-desafio2-tarefas",
            partition_key=dynamodb.Attribute(
                name="pk",
                type=dynamodb.AttributeType.STRING,
            ),
            sort_key=dynamodb.Attribute(
                name="sk",
                type=dynamodb.AttributeType.STRING,
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            encryption=dynamodb.TableEncryption.DEFAULT,
            point_in_time_recovery_specification=(
                dynamodb.PointInTimeRecoverySpecification(
                    point_in_time_recovery_enabled=True,
                )
            ),
            removal_policy=RemovalPolicy.RETAIN,
        )

        CfnOutput(self, "TabelaTarefasNome", value=self.tabela.table_name)
        CfnOutput(self, "TabelaTarefasArn", value=self.tabela.table_arn)
