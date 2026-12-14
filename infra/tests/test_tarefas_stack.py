from pathlib import Path

import pytest
from aws_cdk import App, Environment
from aws_cdk.assertions import Match, Template

from infra.stacks.tarefas import TarefasStack


@pytest.fixture
def template_tarefas(tmp_path: Path) -> Template:
    app = App(outdir=str(tmp_path / "cdk.out"))
    stack = TarefasStack(
        app,
        "TarefasTeste",
        env=Environment(account="111122223333", region="us-east-1"),
    )
    return Template.from_stack(stack)


def test_tabela_utiliza_chaves_do_repositorio_e_cobranca_por_uso(
    template_tarefas: Template,
) -> None:
    template_tarefas.resource_count_is("AWS::DynamoDB::Table", 1)
    template_tarefas.has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
        },
    )
    template_tarefas.resource_count_is("AWS::KMS::Key", 0)


def test_tabela_preserva_dados_e_habilita_recuperacao(
    template_tarefas: Template,
) -> None:
    template_tarefas.has_resource(
        "AWS::DynamoDB::Table",
        {
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
            "Properties": Match.object_like(
                {
                    "PointInTimeRecoverySpecification": {
                        "PointInTimeRecoveryEnabled": True,
                    },
                }
            ),
        },
    )
