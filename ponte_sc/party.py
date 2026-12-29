"""Party (grupo) do jogador, montada só com os avisos do HUD que o jogo grava no Game.log.

O jogo não lista a party no log nem na telemetria: ele avisa quando alguém entra, sai, conecta, desconecta ou vira
líder. Por isso, quem já estava na party antes de você entrar só aparece aqui quando o jogo cita o nome
("parcial"), e o líder fica desconhecido até o primeiro aviso.

Cada aviso ocupa duas linhas do log (título e texto), em inglês ou na tradução da comunidade:
    Added notification "New Party Leader
    <hora> Fulano is now party leader.: " [12] to queue. ...
"""
from __future__ import annotations

import re
import unicodedata
from collections import deque
from datetime import datetime
from difflib import SequenceMatcher

_F = re.I
RE_ENTROU = re.compile(r"^(.+?) (?:has joined the|juntou-se [aà]) party\.?$", _F)
RE_SAIU = re.compile(r"^(.+?) (?:has left the|saiu d[ae]) party\.?$", _F)
RE_EXPULSO = re.compile(r"^(.+?) (?:has been|was) kicked from the party\.?$", _F)
RE_LIDER = re.compile(r"^(.+?) (?:is now (?:the )?party leader|agora é o líder d[ae] party)\.?$", _F)
RE_LANCOU = re.compile(r"^(?:initiated by party leader|iniciado por líder da party) (.+?)\.?$", _F)
RE_REDE = re.compile(r"^(.+?) (connected|disconnected|conectou|desconectou)\.?$", _F)
RE_EU_ENTREI = re.compile(r"^(?:you have joined|você se juntou)\W+party$", _F)
RE_EU_CRIEI = re.compile(r"^you have created\W+party$", _F)
RE_EU_SAI = re.compile(r"^(?:you have (?:left|been kicked from) the party|você saiu d[ao] party)\b", _F)
RE_ACABOU = re.compile(r"^(?:party disbanded|party dissolvida)$", _F)
RE_CONVITE = re.compile(r"^(?:party invite received|convite para party recebido)\b", _F)
RE_LANCEI = re.compile(r"^notifications sent to party members", _F)

FOLGA_SAIDA_S = 10   # avisos atrasados logo depois de sair não reabrem a party


def _chave(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome).casefold()
    return re.sub(r"[^a-z0-9]", "", s)


def _seg(ts: str) -> float:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


class Party:
    def __init__(self):
        self._eventos: deque = deque(maxlen=12)
        self._convite: str | None = None
        self._fim = 0.0
        self._zerar()

    def _zerar(self):
        self.ativa = False
        self.parcial = False
        self.desde = None
        self._lider: dict | None = None
        self._m: list[dict] = []

    # --- nomes: ao entrar o jogo usa o handle ("JALASKA"); ao sair e virar líder, o nome de exibição ("Carlos Jalaska")
    def _achar(self, nome: str) -> dict | None:
        k = _chave(nome)
        for m in self._m:
            if m["nome"].casefold() == nome.casefold() or k and k in m["chaves"]:
                return m
        if len(k) < 4:
            return None
        notas = []
        for m in self._m:
            n = max((1.0 if len(c) >= 4 and (c in k or k in c) else SequenceMatcher(None, k, c).ratio())
                    for c in m["chaves"]) if m["chaves"] else 0
            if n >= 0.8:
                notas.append((n, m))
        notas.sort(key=lambda x: -x[0])
        if not notas or len(notas) > 1 and notas[0][0] == notas[1][0]:
            return None                       # ninguém parecido, ou dois igualmente parecidos: não adivinha
        notas[0][1]["chaves"].add(k)
        return notas[0][1]

    def _por(self, nome: str, ts: str | None, eu: bool = False) -> dict:
        m = self._achar(nome)
        if m is None:
            m = {"nome": nome, "chaves": {_chave(nome)} - {""}, "desde": ts, "eu": eu, "online": True}
            self._m.append(m)
        return m

    def _abrir(self, ts: str, eu: str | None, parcial: bool):
        self._zerar()
        self.ativa, self.parcial, self.desde = True, parcial, ts
        if eu:
            self._por(eu, ts, eu=True)

    def _garantir(self, ts: str, eu: str | None):
        if not self.ativa:
            self._abrir(ts, eu, parcial=True)

    def _evento(self, ts: str, tipo: str, m: dict | None, nome: str):
        self._eventos.append({"hora": ts, "tipo": tipo, "nome": m["nome"] if m else nome, "eu": bool(m and m["eu"])})

    def encerrar(self, ts: str = ""):
        self._zerar()
        self._convite = None
        self._fim = _seg(ts)

    def aviso(self, titulo: str, texto: str, ts: str, eu: str | None) -> bool:
        """Um aviso do HUD (título e texto). Devolve True se era da party."""
        titulo, texto = titulo.strip().rstrip(":").strip(), texto.strip().rstrip(":").strip()
        if RE_CONVITE.match(texto):
            self._convite = titulo
            return False
        if RE_EU_ENTREI.match(f"{titulo} {texto}"):
            self._abrir(ts, eu, parcial=True)
            if self._convite:                  # quem convidou está na party
                self._por(self._convite, None)
            self._convite = None
            return True
        if RE_EU_CRIEI.match(f"{titulo} {texto}"):
            self._abrir(ts, eu, parcial=False)
            self._lider = self._m[0] if self._m else None
            return True
        if RE_EU_SAI.match(titulo) or RE_EU_SAI.match(texto) or RE_ACABOU.match(titulo):
            if self.ativa:
                self._evento(ts, "fim", None, "")
            self.encerrar(ts)
            return True
        if (m := RE_LIDER.match(texto)):
            self._garantir(ts, eu)
            self._lider = self._por(m.group(1), None)
            self._evento(ts, "lider", self._lider, m.group(1))
            return True
        if (m := RE_LANCOU.match(texto)):
            self._garantir(ts, eu)
            self._lider = self._por(m.group(1), None)
            return True
        if RE_LANCEI.match(texto) and eu:
            self._garantir(ts, eu)
            self._lider = self._por(eu, ts, eu=True)
            return True
        if (m := RE_ENTROU.match(texto)):
            self._garantir(ts, eu)
            p = self._por(m.group(1), ts)
            p["online"] = True
            self._evento(ts, "entrou", p, m.group(1))
            return True
        if (m := RE_SAIU.match(texto) or RE_EXPULSO.match(texto)):
            if not self.ativa:
                if _seg(ts) - self._fim < FOLGA_SAIDA_S:
                    return False
                self._garantir(ts, eu)
            p = self._achar(m.group(1))
            self._evento(ts, "saiu", p, m.group(1))
            if p and p["eu"]:
                self.encerrar(ts)
            elif p:
                self._m.remove(p)
                if self._lider is p:
                    self._lider = None
            return True
        if titulo.casefold() == "party" and (m := RE_REDE.match(texto)):
            self._garantir(ts, eu)
            p = self._por(m.group(1), None)
            p["online"] = not m.group(2).casefold().startswith("d")
            self._evento(ts, "voltou" if p["online"] else "caiu", p, m.group(1))
            return True
        return False

    def estado(self) -> dict:
        def pub(m):
            return {"nome": m["nome"], "eu": m["eu"], "online": m["online"], "desde": m["desde"],
                    "lider": m is self._lider}
        return {"ativa": self.ativa, "parcial": self.parcial, "desde": self.desde,
                "lider": pub(self._lider) if self._lider else None,
                "membros": sorted((pub(m) for m in self._m), key=lambda x: (not x["lider"], x["eu"], x["nome"].casefold())),
                "eventos": list(self._eventos)[::-1]}
