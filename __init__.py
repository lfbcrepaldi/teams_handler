"""
teams_handler.py

Handler de logging que envia registros ERROR/CRITICAL para um canal do
Microsoft Teams via Workflow (Power Automate) webhook.

Uso básico:

    import logging
    from teams_handler import TeamsHandler

    logger = logging.getLogger("minha_app")
    logger.setLevel(logging.DEBUG)

    # ... seus outros handlers (arquivo, etc.) ...

    logger.addHandler(TeamsHandler(app_name="minha_app"))

    logger.error("Algo quebrou")      # vai para o Teams
    logger.critical("Tudo quebrou")   # vai para o Teams
    logger.info("Rodando normal")     # NÃO vai para o Teams

Configuração da URL do webhook (uma das duas formas):
    1. Variável de ambiente TEAMS_WEBHOOK_URL (recomendado)
    2. Passar explicitamente: TeamsHandler(webhook_url="...", app_name="...")
"""

from __future__ import annotations

import logging
import os
import socket
from datetime import datetime

import requests


class TeamsHandler(logging.Handler):
    """
    Handler de logging que posta cards no Microsoft Teams (via Workflows).

    Por padrão só processa registros de nível ERROR ou superior — não
    precisa filtrar nada no código que usa o logger, o próprio handler
    já ignora DEBUG/INFO/WARNING.

    Falhas ao enviar para o Teams (rede fora, URL inválida, etc.) são
    silenciosamente ignoradas para nunca interromper a aplicação principal.
    """

    def __init__(
        self,
        app_name: str,
        webhook_url: str | None = None,
        level: int = logging.ERROR,
        timeout: float = 5.0,
    ):
        super().__init__(level=level)
        self.app_name = app_name
        self.webhook_url = webhook_url or os.environ.get("TEAMS_WEBHOOK_URL")
        self.timeout = timeout

        if not self.webhook_url:
            logging.getLogger(__name__).warning(
                "TeamsHandler criado sem webhook_url (nem TEAMS_WEBHOOK_URL "
                "definida). Os alertas não serão enviados ao Teams."
            )

    def emit(self, record: logging.LogRecord) -> None:
        if not self.webhook_url:
            return

        try:
            requests.post(
                self.webhook_url,
                json=self._build_card(record),
                timeout=self.timeout,
            )
        except Exception:
            # Nunca deixe um problema de rede/Teams derrubar a aplicação.
            self.handleError(record)

    def _build_card(self, record: logging.LogRecord) -> dict:
        message = self.format(record) if self.formatter else record.getMessage()
        color = "attention" if record.levelno >= logging.CRITICAL else "warning"
        icon = "🔴" if record.levelno >= logging.CRITICAL else "🟠"
        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")

        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{icon} {record.levelname} — {self.app_name}",
                                "weight": "Bolder",
                                "size": "Medium",
                                "color": color,
                            },
                            {
                                "type": "FactSet",
                                "facts": [
                                    {"title": "Servidor", "value": socket.gethostname()},
                                    {"title": "Módulo", "value": record.name},
                                    {"title": "Horário", "value": timestamp},
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": message,
                                "wrap": True,
                            },
                        ],
                    },
                }
            ],
        }