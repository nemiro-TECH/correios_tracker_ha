"""Coordinator de rastreamento (um por pacote)."""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    API_TIMEOUT,
    DEFAULT_UPDATE_INTERVAL,
    DELIVERED_EVENT_CODES,
    DELIVERED_EVENT_TYPES,
    DELIVERED_STATUSES,
    DOMAIN,
    NOT_DELIVERED_MARKERS,
    TRACKER_API_URL,
)

_LOGGER = logging.getLogger(__name__)


class InvalidApiKey(Exception):
    """Chave de API rejeitada pelo servidor."""


async def async_track(hass: HomeAssistant, api_key: str, code: str) -> tuple[int, Any]:
    """Consulta a API Wonca Labs. Retorna (status_http, corpo_decodificado)."""
    session = async_get_clientsession(hass)
    async with session.post(
        TRACKER_API_URL,
        headers={"Authorization": f"Apikey {api_key}"},
        json={"code": code},
        timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
    ) as resp:
        if resp.status in (401, 403):
            raise InvalidApiKey
        if resp.status != 200:
            return resp.status, None
        body = await resp.json(content_type=None)

    # A API Wonca devolve o resultado num campo "json" como string
    if isinstance(body, dict) and isinstance(body.get("json"), str):
        body = json.loads(body["json"])
    return 200, body


def _format_datetime(value: Any) -> str | None:
    """Aceita string ISO ou o formato {'date': '...'} devolvido pela API."""
    if isinstance(value, dict):
        value = value.get("date")
    return str(value) if value else None


def _format_location(unidade: Any) -> str | None:
    """Monta 'Nome — Cidade/UF' a partir do campo 'unidade' de um evento."""
    if isinstance(unidade, str):
        return unidade.strip() or None
    if not isinstance(unidade, dict):
        return None

    endereco = unidade.get("endereco")
    if not isinstance(endereco, dict):
        endereco = {}

    nome = (unidade.get("nome") or unidade.get("tipo") or "").strip()
    cidade = (endereco.get("cidade") or unidade.get("cidade") or "").strip()
    uf = (endereco.get("uf") or unidade.get("uf") or "").strip()
    cidade_uf = f"{cidade}/{uf}" if cidade and uf else cidade or uf

    if nome and cidade_uf:
        return f"{nome} — {cidade_uf}"
    return nome or cidade_uf or None


def _is_delivered(evento: dict) -> bool:
    codigo = str(evento.get("codigo") or "").upper()
    tipo = str(evento.get("tipo") or "")
    if codigo in DELIVERED_EVENT_CODES and (not tipo or tipo in DELIVERED_EVENT_TYPES):
        return True
    desc = str(evento.get("descricao") or "").lower()
    if any(m in desc for m in NOT_DELIVERED_MARKERS):
        return False
    return any(s in desc for s in DELIVERED_STATUSES)


class CorreiosDataCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator de dados para um pacote específico."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        tracking_code: str,
        description: str,
        api_key: str,
        scan_interval: int = DEFAULT_UPDATE_INTERVAL,
    ) -> None:
        self.tracking_code = tracking_code.upper().strip()
        self.description = description or self.tracking_code
        self.scan_interval = scan_interval
        self.api_key = api_key

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.tracking_code}",
            update_interval=timedelta(minutes=scan_interval),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            status, data = await async_track(self.hass, self.api_key, self.tracking_code)
        except InvalidApiKey as err:
            raise UpdateFailed("Chave de API inválida") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Erro de conexão: {err}") from err
        except ValueError as err:  # JSON inválido
            raise UpdateFailed(f"Resposta inválida da API: {err}") from err

        if status == 404:
            return self._empty("Objeto não encontrado")
        if status != 200:
            raise UpdateFailed(f"Erro HTTP {status}")

        _LOGGER.debug("Resposta API [%s]: %s", self.tracking_code, data)
        return self._parse(data)

    def _empty(self, status: str) -> dict[str, Any]:
        return {
            "tracking_code": self.tracking_code,
            "description": self.description,
            "status": status,
            "is_delivered": False,
            "location": None,
            "last_update": None,
            "events": [],
        }

    def _parse(self, data: Any) -> dict[str, Any]:
        result = self._empty("Sem informações")
        if not isinstance(data, dict):
            return result

        # O objeto pode vir na raiz, em "objeto"/"object" ou numa lista "objetos"
        obj: Any = data.get("objetos") or data.get("objeto") or data.get("object") or data
        if isinstance(obj, list):
            obj = obj[0] if obj else {}
        if not isinstance(obj, dict) or not obj:
            result["status"] = data.get("mensagem") or data.get("message") or result["status"]
            return result

        if obj.get("erro"):
            result["status"] = obj.get("mensagem") or "Erro na API"
            return result

        eventos = [e for e in (obj.get("eventos") or []) if isinstance(e, dict)]
        if not eventos:
            if obj.get("mensagem"):
                result["status"] = obj["mensagem"]
            return result

        ultimo = eventos[0]
        result["status"] = (
            ultimo.get("descricao") or ultimo.get("descricaoWeb") or "Sem informações"
        )
        result["last_update"] = _format_datetime(
            ultimo.get("dtHrCriado") or ultimo.get("dtHrCriato")
        )
        result["location"] = _format_location(ultimo.get("unidade"))
        result["is_delivered"] = _is_delivered(ultimo)
        result["events"] = [
            {
                "data": _format_datetime(e.get("dtHrCriado") or e.get("dtHrCriato")) or "",
                "status": e.get("descricao") or e.get("descricaoWeb") or "",
                "local": _format_location(e.get("unidade")) or "",
            }
            for e in eventos
        ]
        return result
