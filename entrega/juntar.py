"""Reconstrói o ZIP da entrega e verifica a sua integridade antes de o gravar."""
import hashlib
from pathlib import Path

PASTA = Path(__file__).resolve().parent
NOME = "Entrega_Grupo301_Revista.zip"
SHA256 = "8743e4850b34c09f4df1cfa3aca577281491ff3d8b2627cb50db62118d1e93ea"


def main():
    partes = [PASTA / f"{NOME}.{i:03d}" for i in (1, 2)]
    if not all(p.is_file() for p in partes):
        raise SystemExit("Coloque as duas partes na mesma pasta deste programa.")
    dados = b"".join(p.read_bytes() for p in partes)
    if hashlib.sha256(dados).hexdigest() != SHA256:
        raise SystemExit("Uma das partes difere da entrega original. Verifique os ficheiros.")
    destino = PASTA / NOME
    if destino.exists():
        if destino.read_bytes() != dados:
            raise SystemExit("Já existe um ZIP diferente com este nome. O ficheiro foi preservado.")
    else:
        with destino.open("xb") as f:
            f.write(dados)
    print(f"ZIP verificado — {destino}")


if __name__ == "__main__":
    main()
