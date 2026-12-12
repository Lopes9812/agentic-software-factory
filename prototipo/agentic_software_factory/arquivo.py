"""Uma base SQLite por execução. O estado e os eventos são confirmados em conjunto."""
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict

from .auditoria import EventoModulo


class Arquivo:
    def __init__(self, db):
        self.db = db

    def guardar(self, estado):
        self.db.execute("INSERT OR REPLACE INTO estado VALUES (1, ?)", (json.dumps(estado),))

    def carregar(self):
        linha = self.db.execute("SELECT dados FROM estado").fetchone()
        return json.loads(linha[0]) if linha else None

    def acrescentar(self, evento: EventoModulo):
        dados = json.dumps(asdict(evento), default=str, ensure_ascii=False)
        self.db.execute("INSERT INTO eventos(dados) VALUES (?)", (dados,))

    def historico(self):
        for n, dados in self.db.execute("SELECT n, dados FROM eventos ORDER BY n"):
            yield dict(n=n, politica=1, **json.loads(dados))


@contextmanager
def abrir(caminho):
    db = sqlite3.connect(caminho)
    try:
        db.executescript("""
            PRAGMA recursive_triggers = ON;
            CREATE TABLE IF NOT EXISTS estado(id INTEGER PRIMARY KEY, dados TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS eventos(n INTEGER PRIMARY KEY, dados TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS sem_update BEFORE UPDATE ON eventos
            BEGIN SELECT RAISE(ABORT, 'Só acrescento'); END;
            CREATE TRIGGER IF NOT EXISTS sem_delete BEFORE DELETE ON eventos
            BEGIN SELECT RAISE(ABORT, 'Só acrescento'); END;
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield Arquivo(db)
    finally:
        db.close()
