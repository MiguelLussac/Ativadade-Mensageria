# Atividade individual 2 · Mensageria (Rota Vital)

Infraestrutura de Software · ADS · CESAR School · 2026.2

Fila compatível com o Amazon SQS (**ElasticMQ**), um produtor e consumidores que geram a guia de transporte de cada requisição do Rota Vital.

## Caminho escolhido

**Caminho A: ElasticMQ local** (Docker), sem conta em provedor e sem cartão.

## Como rodar

Pré-requisitos: Docker Desktop, AWS CLI v2 (opcional), Python 3.12 e `pip install -r requirements.txt`.

```bash
# Terminal 1: fila no ar (deixar rodando)
docker run --rm -p 9324:9324 softwaremill/elasticmq-native

# Terminal 2: credenciais falsas + criação das filas (fila `guias` + DLQ `guias-dlq`)
export AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x AWS_DEFAULT_REGION=us-east-1
python src/criar_filas.py --dlq
#   equivalente via CLI (sem DLQ):
#   aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 --endpoint-url http://localhost:9324
```

**Parte 1: um consumidor, sem DLQ** (para ver a mensagem inválida reaparecer a cada 15 s)
```bash
python src/criar_filas.py          # fila simples, sem DLQ
python src/consumidor.py           # terminal 3
python src/produtor.py             # terminal 4
```

**Parte 2: dois consumidores + DLQ**
```bash
python src/criar_filas.py --dlq    # recria a fila com RedrivePolicy (maxReceiveCount=3)
python src/consumidor.py           # terminal 3
python src/consumidor.py           # terminal 4 (outro PID)
python src/produtor.py             # terminal 5
```
> Se a fila `guias` já existir com outros atributos, reinicie o container do ElasticMQ antes de recriar.

Estrutura: `src/config.py` (cliente SQS), `src/criar_filas.py`, `src/produtor.py`, `src/consumidor.py`, `evidencias/` (prints).

## O que o código faz

- **Produtor:** publica 20 pedidos válidos (`R-001`…`R-020`) e 1 inválido (sem `requisicaoId`).
- **Consumidor:** recebe até 10 mensagens por vez (long polling de 10 s), processa e **só então** chama `delete_message`. Se `processar` levanta exceção, não apaga e a mensagem volta após o visibility timeout. Também ignora `requisicaoId` já processado (idempotência simples em memória).
- **Fila:** `VisibilityTimeout=15`; com `--dlq`, `RedrivePolicy` com `maxReceiveCount=3` enviando para `guias-dlq`.

## Resultados observados

- **Um consumidor (sem DLQ):** as 20 guias (`G-R-001` a `G-R-020`) foram geradas pelo PID 11288. A mensagem inválida voltou a cada ~15 s com `ApproximateReceiveCount` de 1 até 10 (e continuaria): sem DLQ ela fica em loop. (`evidencias/03-produtor.png`, `evidencias/04-um-consumidor.png`)
- **Dois consumidores (com DLQ):** o PID 4168 processou as guias pares (002, 004, … 020) e o PID 16352 as ímpares (001, 003, … 019). O trabalho foi dividido entre os dois. A mensagem inválida passou pelos dois: contagem 1 (PID 16352), 2 (PID 4168) e 3 (PID 16352). (`evidencias/05-dois-consumidores.png`)
- **DLQ:** após a 3ª tentativa a mensagem inválida parou de voltar e `guias-dlq` ficou com `ApproximateNumberOfMessages` = 1. (`evidencias/06-dlq.png`)
- Fila criada com `VisibilityTimeout=15` e `RedrivePolicy` (`maxReceiveCount=3`): `evidencias/02-fila-criada.png`.

## Perguntas

> **Rascunho: reescrever com suas palavras e conferir se você consegue explicar cada ponto.**

1. **Por que só apagar depois de processar?** Receber uma mensagem não a remove da fila: ela só fica invisível durante o visibility timeout. O `delete_message` é a confirmação de que deu certo. Se eu apagasse antes e o consumidor caísse no meio do processamento, a mensagem estaria perdida e a guia nunca seria gerada. Apagando depois, uma falha faz a mensagem reaparecer e ser tentada de novo.
2. **Divisão entre dois consumidores e ordem?** As mensagens foram divididas entre os dois processos (cada um pegou um lote; ver PIDs nas evidências), então o trabalho foi repartido. A ordem global não foi mantida/garantida: cada consumidor processa o seu lote e os dois andam em paralelo. A documentação do SQS diz que filas **padrão** oferecem ordenação de "melhor esforço" e que as mensagens podem chegar fora de ordem; ordem estrita exige fila **FIFO**.
3. **Entrega pelo menos uma vez: o que exige do consumidor?** Como a mesma mensagem pode chegar duas vezes, o consumidor precisa ser **idempotente**: processar duas vezes deve ter o mesmo efeito que uma. Aqui guardo os `requisicaoId` já tratados e ignoro repetidos. Em produção usaria uma chave única no banco (ex.: `G-<requisicaoId>` como chave primária, ignorando duplicata) ou checaria se a guia já existe antes de criar.
4. **Visibility timeout e DLQ.** Ao receber a mensagem inválida, ela fica invisível por 15 s. Como o processamento falha e não há delete, passados os 15 s ela volta e é recebida de novo, com `ApproximateReceiveCount` aumentando (1, 2, 3…). Sem tratamento isso se repete para sempre ("mensagem venenosa"). A **DLQ** é uma fila separada para onde a mensagem vai depois de `maxReceiveCount` tentativas; assim ela sai da fila principal e pode ser analisada depois, sem travar nem gastar o processamento.
5. **Síncrono × assíncrono no Rota Vital.** Chamando a emissão de guia diretamente, o hospital espera a resposta (simples, resultado imediato), mas depende de o serviço estar no ar e rápido; se cair ou sobrecarregar, a requisição falha. Com fila, o hospital só publica e segue; a emissão acontece quando houver consumidor, picos são absorvidos e falhas são reprocessadas (retry/DLQ). Perde-se o resultado imediato, ganha-se complexidade (idempotência, duplicatas, ordem, monitoramento) e consistência apenas eventual.

## Evidências

Prints reais da minha execução (pasta `evidencias/`):

**Fila criada com visibility timeout (sem DLQ)**
![Fila criada](evidencias/02-fila-criada.png)

**Produtor: 21 mensagens enviadas**
![Produtor](evidencias/03-produtor.png)

**Um consumidor: guias geradas e mensagem inválida voltando (contagem subindo)**
![Um consumidor](evidencias/04-um-consumidor.png)

**Dois consumidores (PIDs diferentes) dividindo as mensagens, com DLQ configurada**
![Dois consumidores](evidencias/05-dois-consumidores.png)

**DLQ com a mensagem inválida (`ApproximateNumberOfMessages` = 1)**
![DLQ](evidencias/06-dlq.png)

## Vídeo (até 3 min)

Link: _(colar aqui)_. Roteiro: (1) ElasticMQ no ar e fila criada · (2) dois consumidores abertos · (3) rodar o produtor e mostrar a divisão por PID · (4) mostrar a inválida voltando com contagem crescente e indo para a DLQ.

## Uso de IA

- **Ferramenta:** Claude (Anthropic).
- **Finalidade:** estrutura do projeto, código do produtor/consumidor/criação de filas e rascunho do README.
- **Como validei:** _(descrever: rodei no meu computador com o ElasticMQ, conferi as saídas e os PIDs, li o código e as respostas, ajustei o texto com minhas palavras)_.
