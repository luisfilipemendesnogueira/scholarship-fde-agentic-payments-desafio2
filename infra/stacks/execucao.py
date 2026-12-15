"""Seller público e execução assíncrona do buyer autenticado."""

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
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as sources
from aws_cdk import aws_logs as logs
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from buyer.agente.modelo import MODELO_ID
from buyer.tarefas.repositorio import LIMITE_EXECUCAO_SEGUNDOS

PREFIXO = "luis-filipe-mendes-nogueira-desafio2"
NOME_ROLE_WORKER = f"{PREFIXO}-worker"


class ExecucaoStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        env: Environment,
        tabela: dynamodb.ITable,
        api_buyer: apigateway.HttpApi,
        user_pool: cognito.IUserPool,
        app_client: cognito.IUserPoolClient,
        role_pagamento_arn: str,
        chave_buyer_arn: str,
        codigo: lambda_.Code,
    ) -> None:
        super().__init__(
            scope, construct_id, env=env, synthesizer=DefaultStackSynthesizer(qualifier="luisfn001")
        )

        def funcao(
            nome: str,
            entrada: str,
            ambiente: dict[str, str],
            *,
            memoria: int = 256,
            timeout: int = 28,
            unica: bool = False,
        ) -> lambda_.Function:
            nome_completo = f"{PREFIXO}-{nome}"
            grupo = logs.LogGroup(
                self,
                f"{nome}Logs",
                log_group_name=f"/aws/lambda/{nome_completo}",
                retention=logs.RetentionDays.ONE_WEEK,
                removal_policy=RemovalPolicy.DESTROY,
            )
            role = iam.Role(
                self,
                f"{nome}Role",
                role_name=nome_completo,
                assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            )
            grupo.grant_write(role)
            resultado = lambda_.Function(
                self,
                nome,
                function_name=nome_completo,
                code=codigo,
                handler=entrada,
                runtime=lambda_.Runtime.PYTHON_3_13,
                architecture=lambda_.Architecture.X86_64,
                memory_size=memoria,
                timeout=Duration.seconds(timeout),
                role=role,
                log_group=grupo,
                environment=ambiente,
                reserved_concurrent_executions=1 if unica else None,
            )
            Validations.of(resultado).acknowledge(
                Acknowledgment(
                    id="AwsSolutions::AwsSolutions-L1",
                    reason="Python 3.13 suportado: ZIP contém wheels Linux CPython 3.13 e é validado "
                    "com a mesma versão usada nos testes. Atualizar runtime exige recompilar o pacote.",
                )
            )
            return resultado

        self.dlq = sqs.Queue(
            self,
            "Falhas",
            queue_name=f"{PREFIXO}-falhas",
            retention_period=Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            enforce_ssl=True,
        )
        self.fila = sqs.Queue(
            self,
            "Fila",
            queue_name=f"{PREFIXO}-tarefas",
            visibility_timeout=Duration.seconds(LIMITE_EXECUCAO_SEGUNDOS * 6),
            receive_message_wait_time=Duration.seconds(20),
            retention_period=Duration.days(4),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            enforce_ssl=True,
            dead_letter_queue=sqs.DeadLetterQueue(queue=self.dlq, max_receive_count=3),
        )
        self.seller = funcao(
            "seller",
            "seller.lambda_handler.handler",
            {
                "SELLER_ADDRESS": "0x26509a79B8470B05848DaAf506f695b04F39B0dd",
            },
            memoria=512,
            timeout=28,
        )
        self.api_seller = apigateway.HttpApi(
            self,
            "SellerApi",
            api_name="luis-filipe-desafio2-seller",
            create_default_stage=False,
        )
        rotas_seller = self.api_seller.add_routes(
            path="/{proxy+}",
            methods=[apigateway.HttpMethod.ANY],
            integration=integrations.HttpLambdaIntegration("SellerIntegration", self.seller),
        )
        for rota in rotas_seller:
            Validations.of(rota).acknowledge(
                Acknowledgment(
                    id="AwsSolutions::AwsSolutions-APIG4",
                    reason="API seller pública por contrato x402: catálogos gratuitos e recursos pagos "
                    "protegidos pelo middleware x402. Cognito protege somente a API buyer. "
                    "Testes do adaptador verificam 402 antes da entrega dos recursos pagos.",
                )
            )
        logs_api = logs.LogGroup(
            self,
            "SellerApiLogs",
            log_group_name="/aws/apigateway/luis-filipe-desafio2-seller",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )
        apigateway.CfnStage(
            self,
            "SellerStage",
            api_id=self.api_seller.api_id,
            stage_name="$default",
            auto_deploy=True,
            access_log_settings=apigateway.CfnStage.AccessLogSettingsProperty(
                destination_arn=logs_api.log_group_arn,
                format='{"requestId":"$context.requestId","routeKey":"$context.routeKey",'
                '"status":"$context.status"}',
            ),
        )

        self.api_tarefas = funcao(
            "tarefas-api",
            "buyer.lambda_tarefas.handler",
            {
                "TABELA_TAREFAS_NOME": tabela.table_name,
                "FILA_TAREFAS_URL": self.fila.queue_url,
                "COGNITO_CLIENT_ID": app_client.user_pool_client_id,
                "COGNITO_ISSUER": f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
            },
        )
        self.api_tarefas.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "dynamodb:GetItem",
                    "dynamodb:PutItem",
                    "dynamodb:Query",
                    "dynamodb:UpdateItem",
                    "dynamodb:DeleteItem",
                ],
                resources=[tabela.table_arn],
            )
        )
        self.fila.grant_send_messages(self.api_tarefas)

        # Recursos no escopo desta stack evitam dependência circular com AcessoStack.
        autorizador = apigateway.CfnAuthorizer(
            self,
            "TarefasAuthorizer",
            api_id=api_buyer.api_id,
            authorizer_type="JWT",
            name="TarefasCognito",
            identity_source=["$request.header.Authorization"],
            jwt_configuration=apigateway.CfnAuthorizer.JWTConfigurationProperty(
                audience=[app_client.user_pool_client_id],
                issuer=f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
            ),
        )
        integracao = apigateway.CfnIntegration(
            self,
            "TarefasIntegration",
            api_id=api_buyer.api_id,
            integration_type="AWS_PROXY",
            integration_method="POST",
            integration_uri=self.api_tarefas.function_arn,
            payload_format_version="2.0",
            timeout_in_millis=29_000,
        )
        for nome, metodo, caminho in (
            ("Criar", "POST", "/buyer/tarefas"),
            ("Consultar", "GET", "/buyer/tarefas/{tarefa_id}"),
            ("Carteira", "GET", "/buyer/carteira"),
            ("ListarConversas", "GET", "/buyer/conversas"),
            ("CriarConversa", "POST", "/buyer/conversas"),
            ("ObterConversa", "GET", "/buyer/conversas/{conversa_id}"),
            ("ExcluirConversa", "DELETE", "/buyer/conversas/{conversa_id}"),
            ("AssociarPedido", "POST", "/buyer/conversas/{conversa_id}/mensagens"),
        ):
            apigateway.CfnRoute(
                self,
                f"{nome}Tarefa",
                api_id=api_buyer.api_id,
                route_key=f"{metodo} {caminho}",
                authorization_type="JWT",
                authorizer_id=autorizador.ref,
                authorization_scopes=["aws.cognito.signin.user.admin"],
                target=f"integrations/{integracao.ref}",
            )
            caminho_arn = caminho.replace("{tarefa_id}", "*").replace("{conversa_id}", "*")
            self.api_tarefas.add_permission(
                f"{nome}ViaApi",
                principal=iam.ServicePrincipal("apigateway.amazonaws.com"),
                source_arn=f"arn:{self.partition}:execute-api:{self.region}:{self.account}:"
                f"{api_buyer.api_id}/*/{metodo}{caminho_arn}",
            )

        self.worker = funcao(
            "worker",
            "buyer.worker.handler",
            {
                "TABELA_TAREFAS_NOME": tabela.table_name,
                "FILA_TAREFAS_ARN": self.fila.queue_arn,
                "PAGAMENTO_ROLE_ARN": role_pagamento_arn,
                "CHAVE_BUYER_ARN": chave_buyer_arn,
                "SELLER_URL": self.api_seller.api_endpoint,
            },
            memoria=512,
            timeout=LIMITE_EXECUCAO_SEGUNDOS,
            unica=True,
        )
        self.worker.add_to_role_policy(
            iam.PolicyStatement(
                actions=["dynamodb:GetItem", "dynamodb:UpdateItem"],
                resources=[tabela.table_arn],
            )
        )
        self.worker.add_to_role_policy(
            iam.PolicyStatement(
                actions=["sts:AssumeRole"],
                resources=[role_pagamento_arn],
            )
        )
        perfil = f"arn:{self.partition}:bedrock:{self.region}:{self.account}:inference-profile/{MODELO_ID}"
        modelo = MODELO_ID.removeprefix("us.")
        modelos = [
            f"arn:{self.partition}:bedrock:{regiao}::foundation-model/{modelo}"
            for regiao in ("us-east-1", "us-east-2", "us-west-1", "us-west-2")
        ]
        self.worker.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=[perfil, *modelos],
            )
        )
        self.worker.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:GetInferenceProfile"],
                resources=[perfil],
            )
        )
        self.worker.add_event_source(
            sources.SqsEventSource(
                self.fila,
                batch_size=1,
                report_batch_item_failures=True,
            )
        )
        CfnOutput(self, "SellerApiUrl", value=self.api_seller.api_endpoint)
        CfnOutput(self, "TarefasUrl", value=f"{api_buyer.api_endpoint}/buyer/tarefas")
        CfnOutput(self, "CarteiraUrl", value=f"{api_buyer.api_endpoint}/buyer/carteira")
        CfnOutput(self, "FilaTarefasUrl", value=self.fila.queue_url)
        CfnOutput(self, "FilaFalhasUrl", value=self.dlq.queue_url)
