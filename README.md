# Teams Logging Handler

Handler de logging para Python que envia registros de nível `ERROR` e `CRITICAL` para um canal do **Microsoft Teams** via Workflow (Power Automate) webhook.

Feito para ser plugado em qualquer projeto Python — basta copiar o arquivo `teams_handler.py` e adicionar uma linha ao seu `logger`.

---

## Sumário

- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Configuração do Webhook no Teams](#configuração-do-webhook-no-teams)
- [Configuração da variável de ambiente](#configuração-da-variável-de-ambiente)
- [Uso básico](#uso-básico)
- [Uso combinado com arquivo de log](#uso-combinado-com-arquivo-de-log)
- [Uso no Windows Task Scheduler](#uso-no-windows-task-scheduler)
- [Referência da API](#referência-da-api)

---

## Requisitos

- Python 3.8+
- Um canal do Microsoft Teams onde você tenha permissão para criar Workflows
- Acesso de rede a partir do servidor para `*.logic.azure.com` (endpoint do Power Automate)

---

## Instalação

1. Copie o arquivo `teams_handler.py` para o seu projeto (ex.: na raiz, ou em `utils/`).
2. Instale as dependências:

```bash
pip install -r requirements.txt
```

Conteúdo do `requirements.txt`:

```
requests>=2.31.0
python-dotenv>=1.0.0
```

> `python-dotenv` só é necessário se você quiser carregar a URL do webhook a partir de um arquivo `.env`. Se preferir definir a variável de ambiente direto no sistema, pode remover essa dependência.

---

## Configuração do Webhook no Teams

O Incoming Webhook clássico foi descontinuado pela Microsoft. O método atual usa **Workflows (Power Automate)**:

1. No canal do Teams onde você quer receber os alertas, clique nos **três pontinhos (...)** ao lado do nome do canal → **Workflows**.
2. Procure e selecione o template **"Post to a channel when a webhook request is received"**.
3. Configure:
   - Nome do fluxo (ex.: `Alertas Produção`)
   - Team e canal de destino
   - Tipo de autenticação (`Anyone` para uso interno simples; `Users in my tenant` para restringir)
4. Clique em **Save**.
5. **Copie a URL do webhook gerada** — ela tem formato `https://prod-XX.westus.logic.azure.com:443/workflows/.../triggers/manual/paths/invoke?...`.

> Se depois precisar recuperar a URL: abra o app Workflows no Teams → selecione o fluxo → **Edit** → expanda o trigger *When a Teams webhook request is received*.

---

## Configuração da variável de ambiente

### Opção A — Arquivo `.env` (recomendado para dev/local)

Crie um arquivo `.env` na raiz do seu projeto (copie de `.env.example`):

```env
TEAMS_WEBHOOK_URL=https://prod-XX.westus.logic.azure.com:443/workflows/xxxxx/...
```

E carregue no início da sua aplicação:

```python
from dotenv import load_dotenv
load_dotenv()  # precisa vir ANTES de instanciar o TeamsHandler
```

⚠️ **Adicione `.env` ao `.gitignore`** — nunca commite a URL do webhook.

```gitignore
.env
```

### Opção B — Variável de ambiente do sistema (recomendado para produção/Windows Server)

No Windows, defina a variável a nível de máquina (para que o Task Scheduler também enxergue):

```powershell
setx TEAMS_WEBHOOK_URL "https://prod-XX.westus.logic.azure.com:443/workflows/..." /M
```

O parâmetro `/M` grava a variável no escopo da máquina. Requer terminal executado como Administrador.

Depois de rodar o `setx`, **feche e reabra qualquer terminal / o Task Scheduler** para que a nova variável seja reconhecida.

### Opção C — Passar explicitamente no código

```python
TeamsHandler(app_name="minha_app", webhook_url="https://...")
```

Não recomendado em produção, mas útil para testes rápidos.

---

## Uso básico

```python
import logging
from teams_handler import TeamsHandler

logger = logging.getLogger("minha_app")
logger.setLevel(logging.DEBUG)

logger.addHandler(TeamsHandler(app_name="minha_app"))

logger.debug("Isso NÃO vai para o Teams")
logger.info("Isso NÃO vai para o Teams")
logger.warning("Isso NÃO vai para o Teams")
logger.error("Isso VAI para o Teams")       # 🟠 warning color
logger.critical("Isso VAI para o Teams")    # 🔴 attention color
```

O handler já vem com `level=logging.ERROR` fixado — não precisa filtrar nada no seu código, mensagens abaixo de ERROR são simplesmente ignoradas por ele.

---

## Uso combinado com arquivo de log

Cenário típico: **todos** os logs vão para arquivo (com rotação), **apenas** ERROR/CRITICAL vão para o Teams.

```python
import logging
from logging.handlers import TimedRotatingFileHandler
from dotenv import load_dotenv
from teams_handler import TeamsHandler

load_dotenv()

APP_NAME = "app_faturas"

logger = logging.getLogger(APP_NAME)
logger.setLevel(logging.DEBUG)

fmt = logging.Formatter(
    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
)

# Arquivo: TUDO (debug -> critical), com rotação diária e 14 dias de histórico
file_handler = TimedRotatingFileHandler(
    f"logs/{APP_NAME}.log",
    when="midnight",
    backupCount=14,
    encoding="utf-8",
)
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(fmt)
logger.addHandler(file_handler)

# Teams: só ERROR e CRITICAL
teams_handler = TeamsHandler(app_name=APP_NAME)
teams_handler.setFormatter(fmt)
logger.addHandler(teams_handler)

# --- pronto para usar ---
logger.info("Aplicação iniciada")
try:
    processar_faturas()
except Exception:
    logger.exception("Falha ao processar faturas")  # inclui traceback no Teams e arquivo
```

---

## Uso no Windows Task Scheduler

Como o Task Scheduler não carrega automaticamente variáveis de sessão do usuário, use uma destas abordagens:

1. **Variável de ambiente de máquina** (via `setx ... /M`, ver [Opção B](#opção-b--variável-de-ambiente-do-sistema-recomendado-para-produçãowindows-server)).
2. **Arquivo `.env` + `load_dotenv()`** — funciona bem, mas garanta que o *"Iniciar em"* (Start in) da tarefa aponte para a pasta do projeto, senão o `.env` não é encontrado.
3. **Passar a URL explicitamente no código**, lendo de um arquivo de configuração próprio do seu projeto.

---

## Referência da API

### `TeamsHandler(app_name, webhook_url=None, level=logging.ERROR, timeout=5.0)`

| Parâmetro     | Tipo           | Default              | Descrição                                                                              |
|---------------|----------------|----------------------|----------------------------------------------------------------------------------------|
| `app_name`    | `str`          | *(obrigatório)*      | Nome da aplicação, aparece no título do card no Teams.                                 |
| `webhook_url` | `str \| None`  | `TEAMS_WEBHOOK_URL`  | URL do webhook do Workflow. Se `None`, lê da variável de ambiente.                     |
| `level`       | `int`          | `logging.ERROR`      | Nível mínimo para enviar ao Teams. Pode aumentar para `logging.CRITICAL` se preferir.  |
| `timeout`     | `float`        | `5.0`                | Timeout (segundos) da requisição HTTP para o webhook.                                  |

**Comportamento em caso de falha:** se a chamada HTTP falhar (rede fora, URL inválida, Teams com problema), o erro é silenciosamente ignorado — a aplicação principal **nunca** é interrompida por uma falha no envio de notificação.

**Formatação:** se você atribuir um `Formatter` ao handler (`handler.setFormatter(fmt)`), o texto formatado aparece no corpo do card. Caso contrário, é usado `record.getMessage()`.