"""Entrada da aplicação CDK."""

from pathlib import Path

from aws_cdk import App, Environment, Validations
from aws_cdk import aws_lambda as lambda_
from cdk_nag import AwsSolutionsChecks

from infra.pacote import caminho_pacote
from infra.stacks.acesso import AcessoStack
from infra.stacks.carteira import CarteiraStack
from infra.stacks.execucao import NOME_ROLE_WORKER, ExecucaoStack
from infra.stacks.tarefas import TarefasStack

app = App()

carteira = CarteiraStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-carteira",
    worker_arn=f"arn:aws:iam::631570928305:role/{NOME_ROLE_WORKER}",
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

acesso = AcessoStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-acesso",
    env=Environment(
        account="631570928305",
        region="us-east-1",
    ),
)

tarefas = TarefasStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-tarefas",
    env=Environment(
        account="631570928305",
        region="us-east-1",
    ),
)

pacote = caminho_pacote(Path(__file__).resolve().parents[1])

ExecucaoStack(
    app,
    "luis-filipe-mendes-nogueira-desafio2-execucao",
    env=Environment(account="631570928305", region="us-east-1"),
    tabela=tarefas.tabela,
    api_buyer=acesso.api,
    user_pool=acesso.user_pool,
    app_client=acesso.app_client,
    role_pagamento_arn=carteira.role_pagamento.role_arn,
    chave_buyer_arn=carteira.chave_buyer.key_arn,
    codigo=lambda_.Code.from_asset(str(pacote)),
)

Validations.of(app).add_plugins(AwsSolutionsChecks(app))

app.synth()
