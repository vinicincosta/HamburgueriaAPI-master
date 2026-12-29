# Hamburgueria API

API em Flask para gerenciar uma hamburgueria: lanches, bebidas, insumos e estoque, receitas, pedidos por mesa, vendas e relatórios. Autenticação por JWT, com permissão por papel (`admin`, `garcom`, `cozinha`, `cliente`).

> Projeto de estudo (SENAI): CRUD, regras de negócio e controle de estoque por receita.

## Estrutura

```
main.py          # configuração (JWT, CORS) e registro das rotas
auth.py          # decorator @roles_required (token + papel)
models.py        # modelos SQLAlchemy e conexão com o banco
criar_admin.py   # cria o primeiro administrador
routes/          # uma Blueprint por assunto
  auth_routes.py        login, cadastros, /teste
  pessoas_routes.py     pessoas
  categorias_routes.py  categorias
  lanches_routes.py     lanches e receita
  bebidas_routes.py     bebidas
  insumos_routes.py     insumos, entradas, lanche x insumo
  pedidos_routes.py     pedidos e status
  vendas_routes.py      vendas e relatórios
services/receita_service.py   regra de receita e baixa de estoque
```

## Como rodar (sem Docker)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # Linux/Mac: cp .env.example .env
```

Preencha `JWT_SECRET_KEY` no `.env` (mínimo 32 caracteres):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Crie o primeiro admin e suba a API:

```bash
python criar_admin.py
python main.py
```

Sem `JWT_SECRET_KEY` (ou com menos de 32 caracteres) a API não sobe.

## Como rodar (Docker)

```bash
copy .env.example .env     # preencha JWT_SECRET_KEY
docker compose up --build
```

O banco SQLite fica na pasta `dados/` do projeto (`BancoRoyal.db`). Para usar o banco que você já tem, copie o `BancoRoyal.db` para dentro de `dados/` antes de subir. Para criar o admin dentro do container:

```bash
docker compose exec api python criar_admin.py
```

## Banco de dados

Padrão: SQLite (`BancoRoyal.db` na pasta do projeto). Para outro banco, defina `DATABASE_URL` no `.env`. As tabelas que faltam são criadas na inicialização; as que já existem não são alteradas.

## Autenticação

1. `POST /login` com `{"email": "...", "senha": "..."}` devolve `access_token`.
2. Nas demais rotas protegidas, envie o header `Authorization: Bearer <access_token>`.
3. Sem token: `401`. Token válido mas papel não permitido: `403`.

## Quem acessa o quê

| Papel | Pode |
|---|---|
| **Público (sem token)** | `POST /login`, `POST /usuarios` (cadastro de cliente, sempre com papel `cliente`), `GET /lanches`, `GET /bebidas`, `GET /get_lanche_id/<id>`, `GET /get_bebida_id/<id>` |
| **cliente** | `POST /pedidos`, `POST /vendas`, `GET /lanche_receita/<id>`, `GET /insumos` (só leitura: ingredientes e preços do cardápio) |
| **garcom** | `POST /pedidos`, `GET /pedidos`, `PUT /pedidos/mesa`, `PUT /pedidos/<id>`, `PUT /pedido/status/<id>`, `POST /vendas`, `GET /clientes`, `GET /lanche_receita/<id>` |
| **cozinha** | `GET /pedidos`, `PUT /pedidos/<id>`, `PUT /pedido/status/<id>`, `POST /vendas`, `GET /vendas/receitas`, `GET /lanche_receita/<id>`, e consulta (só leitura) de `GET /insumos`, `GET /categorias`, `GET /lanche_insumos` |
| **admin** | tudo, incluindo cadastros, edições, exclusões, estoque (insumos/entradas), pessoas e relatórios |
| **qualquer logado** | `GET /teste` |

O papel de cada rota está no decorator `@roles_required(...)` logo abaixo do `@bp.route(...)`. Para mudar, edite essa linha.

## Limitações conhecidas

- Várias rotas ainda mostram `str(e)` em respostas de erro e imprimem dados no console (`print`). O corpo das rotas foi preservado de propósito nesta refatoração.
- Sem testes automatizados e sem migrações (Alembic).
- O papel é lido do banco a cada requisição (e não do token), então alterar o papel de alguém vale na hora; o token só prova quem a pessoa é.
