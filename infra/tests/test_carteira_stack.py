"""Verifica as propriedades e permissões das carteiras."""

from pathlib import Path

import pytest
from aws_cdk import App, Environment
from aws_cdk.assertions import Match, Template

from infra.stacks.carteira import CarteiraStack

OPERADOR_TESTE = "arn:aws:iam::111122223333:role/operador"


@pytest.fixture
def template(tmp_path: Path) -> Template:
    app = App(outdir=str(tmp_path / "cdk.out"))

    stack = CarteiraStack(
        app,
        "CarteiraTeste",
        operador_arn=OPERADOR_TESTE,
        env=Environment(
            account="111122223333",
            region="us-east-1",
        ),
    )

    return Template.from_stack(stack)


def test_duas_chaves_de_assinatura_sao_preservadas(
    template: Template,
) -> None:
    template.resource_count_is("AWS::KMS::Key", 2)

    for chave in template.find_resources("AWS::KMS::Key").values():
        assert chave["Properties"]["KeySpec"] == "ECC_SECG_P256K1"
        assert chave["Properties"]["KeyUsage"] == "SIGN_VERIFY"
        assert chave["DeletionPolicy"] == "Retain"
        assert chave["UpdateReplacePolicy"] == "Retain"


def test_role_confia_no_operador_informado(template: Template) -> None:
    template.has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": [
                    {
                        "Action": "sts:AssumeRole",
                        "Effect": "Allow",
                        "Principal": {"AWS": OPERADOR_TESTE},
                    }
                ],
                "Version": "2012-10-17",
            }
        },
    )


def test_permissao_de_assinatura_aponta_para_chave_buyer(
    template: Template,
) -> None:
    chave_buyer_arn = template.to_json()["Outputs"]["ChaveBuyerArn"]["Value"]

    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        {
                            "Action": "kms:Sign",
                            "Effect": "Allow",
                            "Resource": chave_buyer_arn,
                        }
                    ]
                )
            }
        },
    )


def test_chave_buyer_bloqueia_assinatura_fora_da_role(
    template: Template,
) -> None:
    role_arn = template.to_json()["Outputs"]["RolePagamentoArn"]["Value"]

    template.has_resource_properties(
        "AWS::KMS::Key",
        {
            "KeyPolicy": {
                "Statement": Match.array_with(
                    [
                        {
                            "Sid": "SomenteRolePagamentoPodeAssinar",
                            "Action": "kms:Sign",
                            "Effect": "Deny",
                            "Principal": {"AWS": "*"},
                            "Resource": "*",
                            "Condition": {
                                "ArnNotEquals": {
                                    "aws:PrincipalArn": role_arn,
                                }
                            },
                        }
                    ]
                )
            }
        },
    )
