"""Chaves e permissões das carteiras de teste."""

from aws_cdk import (
    CfnOutput,
    DefaultStackSynthesizer,
    Duration,
    Environment,
    RemovalPolicy,
    Stack,
)
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from constructs import Construct


class CarteiraStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        operador_arn: str,
        env: Environment,
        worker_arn: str | None = None,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            env=env,
            synthesizer=DefaultStackSynthesizer(
                qualifier="luisfn001",
            ),
        )

        self.role_pagamento = iam.Role(
            self,
            "RolePagamento",
            role_name="luis-filipe-mendes-nogueira-desafio2-pagamento",
            assumed_by=iam.ArnPrincipal(operador_arn),
            max_session_duration=Duration.hours(1),
            description="Autoriza pagamentos x402 do buyer em testnet.",
        )

        if worker_arn is not None:
            assert self.role_pagamento.assume_role_policy is not None
            self.role_pagamento.assume_role_policy.add_statements(
                iam.PolicyStatement(
                    actions=["sts:AssumeRole"],
                    principals=[iam.AccountPrincipal(self.account)],
                    conditions={"ArnEquals": {"aws:PrincipalArn": worker_arn}},
                )
            )

        self.chave_buyer = kms.Key(
            self,
            "ChaveBuyer",
            alias="alias/luis-filipe-desafio2-buyer",
            description="Carteira buyer do Desafio 2, Base Sepolia.",
            key_spec=kms.KeySpec.ECC_SECG_P256K1,
            key_usage=kms.KeyUsage.SIGN_VERIFY,
            removal_policy=RemovalPolicy.RETAIN,
        )

        self.chave_seller = kms.Key(
            self,
            "ChaveSeller",
            alias="alias/luis-filipe-desafio2-seller",
            description="Carteira seller do Desafio 2, Base Sepolia.",
            key_spec=kms.KeySpec.ECC_SECG_P256K1,
            key_usage=kms.KeyUsage.SIGN_VERIFY,
            removal_policy=RemovalPolicy.RETAIN,
        )

        self.role_pagamento.add_to_policy(
            iam.PolicyStatement(
                actions=["kms:Sign"],
                resources=[self.chave_buyer.key_arn],
            )
        )

        self.role_pagamento.add_to_policy(
            iam.PolicyStatement(
                actions=["kms:GetPublicKey", "kms:DescribeKey"],
                resources=[
                    self.chave_buyer.key_arn,
                    self.chave_seller.key_arn,
                ],
            )
        )

        self.chave_buyer.add_to_resource_policy(
            iam.PolicyStatement(
                sid="SomenteRolePagamentoPodeAssinar",
                effect=iam.Effect.DENY,
                principals=[iam.AnyPrincipal()],
                actions=["kms:Sign"],
                resources=["*"],
                conditions={
                    "ArnNotEquals": {
                        "aws:PrincipalArn": self.role_pagamento.role_arn,
                    }
                },
            )
        )

        CfnOutput(
            self,
            "ChaveBuyerArn",
            value=self.chave_buyer.key_arn,
        )
        CfnOutput(
            self,
            "ChaveSellerArn",
            value=self.chave_seller.key_arn,
        )
        CfnOutput(
            self,
            "RolePagamentoArn",
            value=self.role_pagamento.role_arn,
        )
