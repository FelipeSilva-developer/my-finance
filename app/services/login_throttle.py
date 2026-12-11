"""Limite de tentativas de login por nome de usuário (proteção contra força bruta).

Estado em memória do processo: não é compartilhado entre workers do servidor.
"""
from __future__ import annotations
import time
from typing import Callable

MAX_FALHAS = 5
JANELA_SEGUNDOS = 15 * 60


class LoginThrottle:
    def __init__(self, relogio: Callable[[], float] = time.monotonic):
        self._relogio = relogio
        self._falhas: dict[str, list[float]] = {}

    def _falhas_recentes(self, username: str) -> list[float]:
        agora = self._relogio()
        recentes = [t for t in self._falhas.get(username, []) if agora - t < JANELA_SEGUNDOS]
        if recentes:
            self._falhas[username] = recentes
        else:
            self._falhas.pop(username, None)
        return recentes

    def bloqueado(self, username: str) -> bool:
        return len(self._falhas_recentes(username)) >= MAX_FALHAS

    def registrar_falha(self, username: str) -> None:
        recentes = self._falhas_recentes(username)
        recentes.append(self._relogio())
        self._falhas[username] = recentes

    def limpar(self, username: str) -> None:
        self._falhas.pop(username, None)


login_throttle = LoginThrottle()
