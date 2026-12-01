import json
import os
from config import cliente_sqs, NOME_FILA

sqs = cliente_sqs()
url = sqs.get_queue_url(QueueName=NOME_FILA)["QueueUrl"]

# Idempotência: guarda os pedidos já processados por este consumidor.
# (Em produção seria um banco/cache compartilhado, ex.: chave única no banco.)
ja_processados = set()


def processar(pedido):
    if "requisicaoId" not in pedido:
        raise ValueError("mensagem sem requisicaoId")
    rid = pedido["requisicaoId"]
    if rid in ja_processados:
        print(os.getpid(), "duplicada, ignorando", rid)
        return
    print(os.getpid(), "guia G-" + rid, pedido.get("hospital"), flush=True)
    ja_processados.add(rid)


print(os.getpid(), "consumidor ouvindo", url, flush=True)
while True:
    resp = sqs.receive_message(
        QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=10,
        MessageSystemAttributeNames=["ApproximateReceiveCount"])
    for m in resp.get("Messages", []):
        try:
            processar(json.loads(m["Body"]))
            # só apaga DEPOIS de processar com sucesso
            sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])
        except Exception as e:
            print(os.getpid(), "falhou; volta para a fila:", e,
                  m.get("Attributes"), flush=True)
