from pathlib import Path

import pytest
from aws_cdk import App, Environment
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Match, Template

from infra.stacks.acesso import AcessoStack
from infra.stacks.carteira import CarteiraStack
from infra.stacks.execucao import NOME_ROLE_WORKER, ExecucaoStack
from infra.stacks.tarefas import TarefasStack


@pytest.fixture
def templates(tmp_path: Path) -> tuple[Template, Template, Template]:
    app = App(outdir=str(tmp_path / "cdk.out"))
    env = Environment(account="111122223333", region="us-east-1")
    carteira = CarteiraStack(
        app,
        "Carteira",
        env=env,
        operador_arn="arn:aws:iam::111122223333:role/operador",
        worker_arn=f"arn:aws:iam::111122223333:role/{NOME_ROLE_WORKER}",
    )
    acesso = AcessoStack(app, "Acesso", env=env)
    tarefas = TarefasStack(app, "Tarefas", env=env)
    execucao = ExecucaoStack(
        app,
        "Execucao",
        env=env,
        tabela=tarefas.tabela,
        api_buyer=acesso.api,
        user_pool=acesso.user_pool,
        app_client=acesso.app_client,
        role_pagamento_arn=carteira.role_pagamento.role_arn,
        chave_buyer_arn=carteira.chave_buyer.key_arn,
        codigo=lambda_.Code.from_inline("def handler(event, context): return {}"),
    )
    # Também verifica que a montagem das quatro stacks não cria ciclos.
    app.synth()
    return Template.from_stack(execucao), Template.from_stack(carteira), Template.from_stack(acesso)


def test_rotas_de_tarefas_exigem_access_token(
    templates: tuple[Template, Template, Template],
) -> None:
    template, _, _ = templates
    for rota in (
        "POST /buyer/tarefas",
        "GET /buyer/tarefas/{tarefa_id}",
        "GET /buyer/carteira",
        "GET /buyer/conversas",
        "POST /buyer/conversas",
        "GET /buyer/conversas/{conversa_id}",
        "DELETE /buyer/conversas/{conversa_id}",
        "POST /buyer/conversas/{conversa_id}/mensagens",
    ):
        template.has_resource_properties(
            "AWS::ApiGatewayV2::Route",
            {
                "RouteKey": rota,
                "AuthorizationType": "JWT",
                "AuthorizationScopes": ["aws.cognito.signin.user.admin"],
                "AuthorizerId": Match.any_value(),
            },
        )


def test_fila_tem_criptografia_dlq_e_tempo_suficiente(
    templates: tuple[Template, Template, Template],
) -> None:
    template, _, _ = templates
    template.resource_count_is("AWS::SQS::Queue", 2)
    template.has_resource_properties(
        "AWS::SQS::Queue",
        {
            "VisibilityTimeout": 3600,
            "SqsManagedSseEnabled": True,
            "RedrivePolicy": {"deadLetterTargetArn": Match.any_value(), "maxReceiveCount": 3},
        },
    )
    template.has_resource_properties(
        "AWS::Lambda::EventSourceMapping",
        {
            "BatchSize": 1,
            "FunctionResponseTypes": ["ReportBatchItemFailures"],
        },
    )
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "buyer.worker.handler",
            "Timeout": 600,
            "ReservedConcurrentExecutions": 1,
            "Architectures": ["x86_64"],
        },
    )
    template.resource_count_is("AWS::KMS::Key", 0)
    template.resource_count_is("AWS::EC2::NatGateway", 0)


def acoes_da_role(template: Template, nome: str) -> list[str]:
    roles = template.find_resources("AWS::IAM::Role")
    identificador = next(i for i, r in roles.items() if r["Properties"]["RoleName"] == nome)
    acoes: list[str] = []
    for politica in template.find_resources("AWS::IAM::Policy").values():
        if {"Ref": identificador} not in politica["Properties"]["Roles"]:
            continue
        for statement in politica["Properties"]["PolicyDocument"]["Statement"]:
            valor = statement["Action"]
            acoes.extend([valor] if isinstance(valor, str) else valor)
    return acoes


def test_permissoes_separam_api_seller_worker(
    templates: tuple[Template, Template, Template],
) -> None:
    template, _, _ = templates
    prefixo = "luis-filipe-mendes-nogueira-desafio2"
    api = acoes_da_role(template, f"{prefixo}-tarefas-api")
    seller = acoes_da_role(template, f"{prefixo}-seller")
    worker = acoes_da_role(template, NOME_ROLE_WORKER)
    assert "sqs:SendMessage" in api
    assert "dynamodb:PutItem" in api
    assert not any(a.startswith(("kms:", "bedrock:", "sts:")) for a in api + seller)
    assert "bedrock:InvokeModelWithResponseStream" in worker
    assert "sts:AssumeRole" in worker
    assert not any(a.startswith("kms:") for a in worker)


def test_role_pagamento_confia_somente_no_worker_nomeado(
    templates: tuple[Template, Template, Template],
) -> None:
    _, carteira, _ = templates
    carteira.has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": "sts:AssumeRole",
                                "Effect": "Allow",
                                "Condition": {
                                    "ArnEquals": {
                                        "aws:PrincipalArn": f"arn:aws:iam::111122223333:role/{NOME_ROLE_WORKER}"
                                    }
                                },
                            }
                        )
                    ]
                )
            },
        },
    )


def test_frontend_local_tem_cors_sem_curinga(
    templates: tuple[Template, Template, Template],
) -> None:
    _, _, acesso = templates
    acesso.has_resource_properties(
        "AWS::ApiGatewayV2::Api",
        {
            "CorsConfiguration": {
                "AllowOrigins": ["http://localhost:5173", "http://127.0.0.1:5173"],
                "AllowHeaders": ["Authorization", "Content-Type"],
                "AllowMethods": ["GET", "POST", "DELETE", "OPTIONS"],
                "MaxAge": 600,
            },
        },
    )


def test_seller_publico_tem_logs_sem_cabecalhos(
    templates: tuple[Template, Template, Template],
) -> None:
    template, _, _ = templates
    template.has_resource_properties(
        "AWS::ApiGatewayV2::Stage",
        {
            "AccessLogSettings": {
                "DestinationArn": Match.any_value(),
                "Format": '{"requestId":"$context.requestId",'
                '"routeKey":"$context.routeKey","status":"$context.status"}',
            },
        },
    )
    funcoes = template.find_resources("AWS::Lambda::Function")
    for recurso in funcoes.values():
        assert "VpcConfig" not in recurso["Properties"]
