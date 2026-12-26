"""Cria o primeiro administrador. Rode uma vez: python criar_admin.py

Necessário porque o cadastro de pessoas (POST /cadastro_pessoas_login) agora exige
um admin logado, e no banco novo ainda não existe nenhum.
"""
from getpass import getpass

from sqlalchemy import select

from models import Pessoa, init_db, local_session

init_db()
nome = input("Nome (até 20 caracteres): ").strip()
email = input("E-mail: ").strip().lower()
senha = getpass("Senha (mín. 8): ")
if not nome or len(nome) > 20 or not email or len(senha) < 8:
    raise SystemExit("Preencha nome (até 20 caracteres), e-mail e uma senha com 8+ caracteres.")

db_session = local_session()
try:
    if db_session.execute(select(Pessoa).where(Pessoa.email == email)).scalar():
        raise SystemExit("Já existe uma pessoa com esse e-mail.")
    admin = Pessoa(nome_pessoa=nome, email=email, papel="admin", status_pessoa="Ativo")
    admin.set_senha_hash(senha)
    admin.save(db_session)
    print("Administrador criado.")
finally:
    db_session.close()
