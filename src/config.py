"""Configuração compartilhada: aponta para o ElasticMQ local (Caminho A).

Para usar o Amazon SQS de verdade (Caminho B), defina SQS_ENDPOINT="" e
configure as credenciais com `aws configure` (nunca no código).
"""
import os
import boto3

ENDPOINT = os.environ.get("SQS_ENDPOINT", "http://localhost:9324")
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
NOME_FILA = "guias"
NOME_DLQ = "guias-dlq"


def cliente_sqs():
    if ENDPOINT:  # ElasticMQ aceita qualquer credencial
        return boto3.client(
            "sqs", endpoint_url=ENDPOINT, region_name=REGION,
            aws_access_key_id="x", aws_secret_access_key="x")
    return boto3.client("sqs", region_name=REGION)  # SQS real: credenciais da CLI
