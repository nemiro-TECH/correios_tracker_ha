"""Constantes do Correios Tracker."""
from __future__ import annotations

import re
from typing import Final

DOMAIN: Final = "correios_tracker"
VERSION: Final = "0.2.0"

DEFAULT_UPDATE_INTERVAL: Final = 120  # minutos
MIN_UPDATE_INTERVAL: Final = 15
MAX_UPDATE_INTERVAL: Final = 10000

CONF_API_KEY: Final = "api_key"
CONF_TRACKING_CODE: Final = "tracking_code"
CONF_DESCRIPTION: Final = "description"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_PACKAGES: Final = "packages"

TRACKER_API_URL: Final = "https://api-labs.wonca.com.br/wonca.labs.v1.LabsService/Track"
API_TIMEOUT: Final = 30  # segundos

# Aceita Correios (AA123456789BR) e Total Express (TX...)
TRACKING_REGEX: Final = re.compile(r"^([A-Z]{2}\d{9}[A-Z]{2}|TX[A-Z0-9]+)$", re.IGNORECASE)

# Códigos de evento dos Correios que indicam entrega concluída
DELIVERED_EVENT_CODES: Final = {"BDE", "BDI", "BDR"}
DELIVERED_EVENT_TYPES: Final = {"01"}
DELIVERED_STATUSES: Final = ("entregue ao destinatário", "objeto entregue", "entregue")
NOT_DELIVERED_MARKERS: Final = ("não entregue", "nao entregue", "não foi entregue")

# Atributos expostos nos sensores (usados também pelo cartão Lovelace)
ATTR_TRACKING_CODE: Final = "codigo_objeto"
ATTR_DESCRIPTION: Final = "descricao"
ATTR_LAST_UPDATE: Final = "ultima_atualizacao"
ATTR_LOCATION: Final = "localizacao"
ATTR_EVENTS: Final = "movimentacoes"
ATTR_DELIVERED: Final = "entregue"
ATTR_SCAN_INTERVAL: Final = "intervalo_atualizacao"

# Cartão Lovelace servido pela própria integração
FRONTEND_URL_BASE: Final = f"/{DOMAIN}"
CARD_FILENAME: Final = "correios-tracker-card.js"
CARD_URL: Final = f"{FRONTEND_URL_BASE}/{CARD_FILENAME}"
