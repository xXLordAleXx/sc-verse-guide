"""Lê as definições protobuf da API de telemetria de dentro do StarCitizen.exe.

O executável carrega os FileDescriptorProto serializados (arquivos
sc/game/telemetry/v1/*.proto). Lendo do exe instalado, a ferramenta sempre
corresponde à versão do jogo, mesmo depois de um patch. Resultado em cache por
tamanho + data do exe.
"""

from __future__ import annotations

import mmap
from pathlib import Path

from google.protobuf import descriptor_pb2

from .caminhos import pasta_dados

SERVICO = "sc.game.telemetry.v1.GameTelemetryService"
MARCADOR = b"sc/game/"  # telemetria e qualquer outro serviço do jogo (ex.: ações)

# Campos válidos de um FileDescriptorProto: número -> tipo de fio (0 = varint, 2 = bytes)
_CAMPOS_FDP = {1: 2, 2: 2, 3: 2, 4: 2, 5: 2, 6: 2, 7: 2, 8: 2, 9: 2, 10: 0, 11: 0, 12: 2, 13: 2, 14: 0}


def _ler_varint(buf, pos: int) -> tuple[int, int]:
    valor, desloc = 0, 0
    while pos < len(buf) and desloc <= 63:
        b = buf[pos]
        pos += 1
        valor |= (b & 0x7F) << desloc
        if b < 0x80:
            return valor, pos
        desloc += 7
    raise ValueError("varint inválido")


def _fim_da_mensagem(buf, inicio: int, max_tam: int = 4 << 20) -> int:
    """Avança campo a campo enquanto parecer um FileDescriptorProto válido."""
    pos, limite, viu_nome = inicio, min(len(buf), inicio + max_tam), False
    while pos < limite:
        try:
            tag, p = _ler_varint(buf, pos)
            campo, tipo = tag >> 3, tag & 7
            if _CAMPOS_FDP.get(campo) != tipo or (campo == 1 and viu_nome):
                break
            if tipo == 0:
                _, p = _ler_varint(buf, p)
            else:
                n, p = _ler_varint(buf, p)
                p += n
        except ValueError:
            break
        if p > limite:
            break
        viu_nome = viu_nome or campo == 1
        pos = p
    return pos


def extrair(exe: Path) -> descriptor_pb2.FileDescriptorSet:
    achados: dict[str, descriptor_pb2.FileDescriptorProto] = {}
    with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as dados:
        pos = dados.find(MARCADOR)
        while pos != -1:
            # O nome do arquivo é o campo 1: byte 0x0A + varint do tamanho + texto
            for recuo in (2, 3):
                ini = pos - recuo
                if ini < 0 or dados[ini] != 0x0A:
                    continue
                try:
                    tam, p = _ler_varint(dados, ini + 1)
                except ValueError:
                    continue
                if p != pos or not bytes(dados[pos:pos + tam]).endswith(b".proto"):
                    continue
                fdp = descriptor_pb2.FileDescriptorProto()
                try:
                    fdp.ParseFromString(bytes(dados[ini:_fim_da_mensagem(dados, ini)]))
                except Exception:
                    continue
                if fdp.name and (fdp.name not in achados or fdp.ByteSize() > achados[fdp.name].ByteSize()):
                    achados[fdp.name] = fdp
            pos = dados.find(MARCADOR, pos + 1)

    # Ordena com dependências primeiro, para o DescriptorPool aceitar.
    ordem: list[descriptor_pb2.FileDescriptorProto] = []
    nomes_ok: set[str] = set()
    restantes = dict(achados)
    while restantes:
        avancou = False
        for nome, fdp in list(restantes.items()):
            if all(d in nomes_ok or d not in achados for d in fdp.dependency):
                ordem.append(fdp)
                nomes_ok.add(nome)
                del restantes[nome]
                avancou = True
        if not avancou:
            ordem.extend(restantes.values())
            break
    fds = descriptor_pb2.FileDescriptorSet()
    fds.file.extend(ordem)
    return fds


def tem_servico(fds: descriptor_pb2.FileDescriptorSet) -> bool:
    return any(f"{f.package}.{s.name}" == SERVICO for f in fds.file for s in f.service)


def carregar(exe: Path) -> descriptor_pb2.FileDescriptorSet:
    st = exe.stat()
    cache = pasta_dados() / f"protos2-{st.st_size}-{int(st.st_mtime)}.bin"
    if cache.exists():
        fds = descriptor_pb2.FileDescriptorSet()
        fds.ParseFromString(cache.read_bytes())
        if tem_servico(fds):
            return fds
    fds = extrair(exe)
    if not tem_servico(fds):
        raise RuntimeError("Esta versão do jogo não tem o serviço de telemetria (ou o formato mudou).")
    cache.write_bytes(fds.SerializeToString())
    return fds
