"""Entrada da aplicação CDK."""

from aws_cdk import App, Environment, Validations
from cdk_nag import AwsSolutionsChecks

from infra.acesso_stack import AcessoStack
from infra.carteira_stack import CarteiraStack
from infra.tarefas_stack import TarefasStack

app = App()

CarteiraStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-carteira",
    operador_arn=(
        "arn:aws:iam::631570928305:"
        "role/aws-reserved/sso.amazonaws.com/"
        "AWSReservedSSO_AlunoAdmin_95f91ac892d759d3"
    ),
    env=Environment(
        account="631570928305",
        region="us-east-1",
    ),
)

AcessoStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-acesso",
    env=Environment(
        account="631570928305",
        region="us-east-1",
    ),
)

TarefasStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-tarefas",
    env=Environment(
        account="631570928305",
        region="us-east-1",
    ),
)

Validations.of(app).add_plugins(AwsSolutionsChecks(app))

app.synth()
