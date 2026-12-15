"""Infraestrutura de autenticação por convite."""

from pathlib import Path

from aws_cdk import (
    Acknowledgment,
    CfnOutput,
    DefaultStackSynthesizer,
    Duration,
    Environment,
    RemovalPolicy,
    Stack,
    Validations,
)
from aws_cdk import aws_apigatewayv2 as apigateway
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct


class AcessoStack(Stack):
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
            synthesizer=DefaultStackSynthesizer(
                qualifier="luisfn001",
            ),
        )

        self.user_pool = cognito.UserPool(
            self,
            "Usuarios",
            user_pool_name="luis-filipe-desafio2-usuarios",
            feature_plan=cognito.FeaturePlan.LITE,
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(
                    required=True,
                    mutable=True,
                ),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=True,
                temp_password_validity=Duration.days(7),
            ),
            user_invitation=cognito.UserInvitationConfig(
                email_subject="Convite — Viagens no Vale do Aço",
                email_body=(
                    "Você recebeu acesso à demonstração Viagens no Vale do Aço "
                    'do projeto "luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2".'
                    "<br>Usuário: {username}"
                    "<br>Senha temporária: {####}"
                    "<br>No primeiro acesso, defina uma nova senha."
                ),
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=RemovalPolicy.RETAIN,
        )

        Validations.of(self.user_pool).acknowledge(
            Acknowledgment(
                id="AwsSolutions::AwsSolutions-COG8",
                reason=(
                    "Plano Lite escolhido para esta demonstração educacional "
                    "com limite de custo AWS. Cadastro público desabilitado "
                    "e acesso somente por convite. Os recursos adicionais "
                    "do plano Plus não fazem parte do escopo atual."
                ),
            ),
        )

        self.app_client = self.user_pool.add_client(
            "Frontend",
            user_pool_client_name="luis-filipe-desafio2-frontend",
            generate_secret=False,
            auth_flows=cognito.AuthFlow(
                user_srp=True,
                user_password=True,
            ),
            disable_o_auth=True,
            prevent_user_existence_errors=True,
            enable_token_revocation=True,
            access_token_validity=Duration.hours(1),
            id_token_validity=Duration.hours(1),
            refresh_token_validity=Duration.days(1),
        )

        nome_funcao = "luis-filipe-mendes-nogueira-desafio2-sessao"

        grupo_logs = logs.LogGroup(
            self,
            "SessaoLogs",
            log_group_name=f"/aws/lambda/{nome_funcao}",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

        role_sessao = iam.Role(
            self,
            "RoleSessao",
            role_name=nome_funcao,
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        )

        grupo_logs.grant_write(role_sessao)

        self.funcao_sessao = lambda_.Function(
            self,
            "Sessao",
            function_name=nome_funcao,
            runtime=lambda_.Runtime.PYTHON_3_15,
            architecture=lambda_.Architecture.ARM_64,
            handler="handler.handler",
            code=lambda_.Code.from_asset(
                str(Path(__file__).resolve().parents[2] / "buyer" / "acesso"),
                exclude=["__pycache__", "*.pyc"],
            ),
            role=role_sessao,
            log_group=grupo_logs,
            memory_size=128,
            timeout=Duration.seconds(5),
            environment={
                "COGNITO_CLIENT_ID": self.app_client.user_pool_client_id,
                "COGNITO_ISSUER": self.user_pool.user_pool_provider_url,
            },
        )

        autorizador = authorizers.HttpJwtAuthorizer(
            "CognitoAuthorizer",
            jwt_issuer=self.user_pool.user_pool_provider_url,
            jwt_audience=[self.app_client.user_pool_client_id],
        )

        self.api = apigateway.HttpApi(
            self,
            "BuyerApi",
            api_name="luis-filipe-desafio2-buyer",
            create_default_stage=False,
            cors_preflight=apigateway.CorsPreflightOptions(
                allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                allow_methods=[
                    apigateway.CorsHttpMethod.GET,
                    apigateway.CorsHttpMethod.POST,
                    apigateway.CorsHttpMethod.DELETE,
                    apigateway.CorsHttpMethod.OPTIONS,
                ],
                allow_headers=["Authorization", "Content-Type"],
                max_age=Duration.minutes(10),
            ),
            default_authorizer=autorizador,
            default_authorization_scopes=[
                "aws.cognito.signin.user.admin",
            ],
        )

        logs_api = logs.LogGroup(
            self,
            "ApiAcessoLogs",
            log_group_name="/aws/apigateway/luis-filipe-desafio2-buyer",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

        apigateway.CfnStage(
            self,
            "BuyerStage",
            api_id=self.api.api_id,
            stage_name="$default",
            auto_deploy=True,
            access_log_settings=apigateway.CfnStage.AccessLogSettingsProperty(
                destination_arn=logs_api.log_group_arn,
                format=(
                    '{"requestId":"$context.requestId",'
                    '"routeKey":"$context.routeKey",'
                    '"status":"$context.status"}'
                ),
            ),
        )

        self.api.add_routes(
            path="/buyer/sessao",
            methods=[apigateway.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "SessaoIntegration",
                handler=self.funcao_sessao,
                payload_format_version=(apigateway.PayloadFormatVersion.VERSION_2_0),
            ),
        )

        CfnOutput(
            self,
            "BuyerApiUrl",
            value=self.api.api_endpoint,
        )

        CfnOutput(
            self,
            "SessaoUrl",
            value=f"{self.api.api_endpoint}/buyer/sessao",
        )

        CfnOutput(
            self,
            "UserPoolId",
            value=self.user_pool.user_pool_id,
        )

        CfnOutput(
            self,
            "AppClientId",
            value=self.app_client.user_pool_client_id,
        )

        CfnOutput(
            self,
            "Issuer",
            value=self.user_pool.user_pool_provider_url,
        )
