"""Cria a fila `guias` (visibility timeout 15s) e, opcionalmente, a DLQ.

Uso:
    python src/criar_filas.py          # fila simples (sem DLQ)
    python src/criar_filas.py --dlq    # fila com DLQ (maxReceiveCount=3)
"""
import json
import sys
from config import cliente_sqs, NOME_FILA, NOME_DLQ

sqs = cliente_sqs()
usar_dlq = "--dlq" in sys.argv
attrs = {"VisibilityTimeout": "15"}

if usar_dlq:
    dlq_url = sqs.create_queue(QueueName=NOME_DLQ)["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(
        QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    attrs["RedrivePolicy"] = json.dumps(
        {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3})
    print("DLQ criada:", dlq_url)

url = sqs.create_queue(QueueName=NOME_FILA, Attributes=attrs)["QueueUrl"]
print("Fila criada:", url, attrs)
