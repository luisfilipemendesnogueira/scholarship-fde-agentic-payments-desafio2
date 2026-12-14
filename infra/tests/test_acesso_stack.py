from pathlib import Path

import pytest
from aws_cdk import App, Environment
from aws_cdk.assertions import Match, Template

from infra.stacks.acesso import AcessoStack


@pytest.fixture
def template_acesso(tmp_path: Path) -> Template:
    app = App(outdir=str(tmp_path / "cdk.out"))

    stack = AcessoStack(
        app,
        "AcessoTeste",
        env=Environment(
            account="111122223333",
            region="us-east-1",
        ),
    )

    return Template.from_stack(stack)


def test_cadastro_publico_esta_desabilitado(
    template_acesso: Template,
) -> None:
    template_acesso.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "AdminCreateUserConfig": {
                "AllowAdminCreateUserOnly": True,
            },
            "UserPoolTier": "LITE",
        },
    )


def test_cliente_do_frontend_nao_tem_segredo(
    template_acesso: Template,
) -> None:
    template_acesso.has_resource_properties(
        "AWS::Cognito::UserPoolClient",
        {
            "GenerateSecret": False,
            "PreventUserExistenceErrors": "ENABLED",
            "EnableTokenRevocation": True,
            "ExplicitAuthFlows": Match.array_with(
                [
                    "ALLOW_USER_PASSWORD_AUTH",
                    "ALLOW_USER_SRP_AUTH",
                ]
            ),
        },
    )


def test_rota_de_sessao_exige_jwt_e_escopo(
    template_acesso: Template,
) -> None:
    template_acesso.has_resource_properties(
        "AWS::ApiGatewayV2::Route",
        {
            "RouteKey": "GET /buyer/sessao",
            "AuthorizationType": "JWT",
            "AuthorizationScopes": [
                "aws.cognito.signin.user.admin",
            ],
            "AuthorizerId": Match.any_value(),
        },
    )


def test_autorizador_utiliza_header_de_autorizacao(
    template_acesso: Template,
) -> None:
    template_acesso.has_resource_properties(
        "AWS::ApiGatewayV2::Authorizer",
        {
            "AuthorizerType": "JWT",
            "IdentitySource": ["$request.header.Authorization"],
            "JwtConfiguration": {
                "Audience": Match.any_value(),
                "Issuer": Match.any_value(),
            },
        },
    )


def test_role_de_sessao_nao_recebe_permissoes_de_pagamento_ou_inferencia(
    template_acesso: Template,
) -> None:
    template_acesso.resource_count_is("AWS::Lambda::Function", 1)

    politicas = template_acesso.find_resources("AWS::IAM::Policy")

    for politica in politicas.values():
        documentos = politica["Properties"]["PolicyDocument"]

        for declaracao in documentos["Statement"]:
            acoes = declaracao["Action"]

            if isinstance(acoes, str):
                acoes = [acoes]

            for acao in acoes:
                assert not acao.lower().startswith(("kms:", "bedrock:"))
                assert acao != "*"


def test_api_tem_logs_de_acesso_sem_registrar_token(
    template_acesso: Template,
) -> None:
    template_acesso.has_resource_properties(
        "AWS::ApiGatewayV2::Stage",
        {
            "StageName": "$default",
            "AccessLogSettings": {
                "DestinationArn": Match.any_value(),
                "Format": (
                    '{"requestId":"$context.requestId",'
                    '"routeKey":"$context.routeKey",'
                    '"status":"$context.status"}'
                ),
            },
        },
    )


def test_role_de_sessao_pode_gravar_logs(
    template_acesso: Template,
) -> None:
    grupos = template_acesso.find_resources("AWS::Logs::LogGroup")
    grupo_sessao = next(
        identificador
        for identificador, recurso in grupos.items()
        if recurso["Properties"]["LogGroupName"]
        == "/aws/lambda/luis-filipe-mendes-nogueira-desafio2-sessao"
    )
    roles = template_acesso.find_resources("AWS::IAM::Role")
    role_sessao = next(
        identificador
        for identificador, recurso in roles.items()
        if recurso["Properties"]["RoleName"] == "luis-filipe-mendes-nogueira-desafio2-sessao"
    )

    template_acesso.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "Roles": [{"Ref": role_sessao}],
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": Match.array_with(
                                    [
                                        "logs:CreateLogStream",
                                        "logs:PutLogEvents",
                                    ]
                                ),
                                "Effect": "Allow",
                                "Resource": {"Fn::GetAtt": [grupo_sessao, "Arn"]},
                            }
                        ),
                    ]
                ),
            },
        },
    )
