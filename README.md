# CS2 Evolution

Sistema *local-first* de análise de partidas (`.dem`) e evolução individual para jogadores de Counter-Strike 2.

Para detalhes do escopo, arquitetura e contrato JSON (`1.0.0`), consulte:
- [docs/01-visao-e-escopo.md](docs/01-visao-e-escopo.md)
- [docs/02-arquitetura-e-contrato.md](docs/02-arquitetura-e-contrato.md)

## Estrutura do Repositório

```text
.
├── docs/          # Visão, arquitetura/contrato JSON, regras, curadoria e decisões
├── samples/       # Demos .dem locais para testes (ignoradas no Git)
├── src/cs2_agent/ # Pacote Python (Camadas L0/L1, contrato Pydantic, CLI, reconciliação)
├── tests/         # Suíte de testes automatizados (pytest)
├── pyproject.toml
└── README.md
```

## Ambiente Python

Requer Python `>= 3.11`.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Uso da CLI (`cs2-agent`)

```powershell
# Processar uma demo .dem, validar o contrato 1.0.0 e imprimir K/D/A + placar por round
cs2-agent parse samples/partida.dem --focus-steamid 76561198000000001 -o out.json --reconcile

# Reconciliar um JSON já extraído (ou diretamente uma .dem)
cs2-agent reconcile out.json

# Validar estritamente um JSON contra o contrato
cs2-agent validate out.json

# Exportar o JSON Schema estrito
cs2-agent schema -o schema.json
```

*(Também é possível executar via `python -m cs2_agent ...`.)*

## Executando os Testes

Com o ambiente virtual ativado:

```bash
pytest -v
```

## Demos de Teste (`samples/`)

Coloque arquivos `.dem` locais dentro de `samples/` para testes e reconciliação manual contra o placar do CS2. Todo o conteúdo de `samples/` (exceto `.gitkeep`) e arquivos `*.dem` são ignorados pelo `.gitignore`.
