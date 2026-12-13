"""Configuração do modelo utilizado pelo agente."""

import boto3
from botocore.config import Config
from strands.models import BedrockModel

MODELO_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"


def criar_modelo(perfil_aws: str | None = None) -> BedrockModel:
    sessao = boto3.Session(
        profile_name=perfil_aws,
        region_name="us-east-1",
    )

    return BedrockModel(
        model_id=MODELO_ID,
        boto_session=sessao,
        boto_client_config=Config(
            connect_timeout=5,
            read_timeout=90,
            retries={
                "mode": "standard",
                "total_max_attempts": 1,
            },
        ),
        max_tokens=1024,
        temperature=0,
        streaming=True,
    )
