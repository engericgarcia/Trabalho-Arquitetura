# AdotaPet 🐾: adoção responsável de animais em microsserviços

Projeto da avaliação de **Sistemas Distribuídos**, Centro Universitário SATC.
Professora: Dra. Kajiana Nuernberg Sartor Vidotto.

Back-end com **Python, Flask, Flask-SQLAlchemy (SQLite), API REST com JSON e requests**, seguindo a estrutura da atividade guiada (Contas e Movimentos).

| Integrante | Serviço sob responsabilidade |
|---|---|
| _nome do integrante 1_ | `servico_abrigos` (5001) |
| _nome do integrante 2_ | `servico_animais` (5002) |
| _nome do integrante 3_ | `servico_adotantes` (5003) |
| _nome do integrante 4_ | `servico_adocoes` (5004) |

---

## 1. Documento de requisitos

### 1.1 Propósito do sistema

Conectar abrigos e ONGs de proteção animal a pessoas que querem adotar, promovendo uma **adoção responsável**: o sistema só conclui uma adoção quando o adotante está apto, o animal está disponível e o animal combina com a moradia do adotante. Também mantém o histórico de adoções de cada pessoa e o placar de adoções de cada abrigo.

### 1.2 Usuários

- **Voluntário ou funcionário do abrigo:** cadastra o abrigo e os animais, atualiza os dados e acompanha quantas adoções o abrigo já fez.
- **Adotante:** pessoa que se cadastra (com o tipo de moradia) para adotar um animal.
- **Equipe de triagem da plataforma:** avalia a compatibilidade, registra e cancela adoções.

> Como o projeto é só o back-end, esses usuários acessam o sistema por um aplicativo cliente. Nos testes, o **Thunder Client** faz esse papel.

### 1.3 Requisitos funcionais

| Código | Requisito |
|---|---|
| RF01 | Cadastrar, listar, consultar, editar e inativar abrigos. |
| RF02 | Cadastrar, listar (com filtros), consultar, editar e remover animais. |
| RF03 | Ao cadastrar ou transferir um animal, conferir no serviço de Abrigos se o abrigo existe, está ativo e tem vaga. |
| RF04 | Ao consultar um animal, exibir os dados do abrigo onde ele está. |
| RF05 | Consultar um abrigo junto com a lista dos seus animais. |
| RF06 | Cadastrar, listar, consultar, editar e inativar adotantes (o e-mail não pode se repetir). |
| RF07 | Informar se um adotante está apto a adotar (cadastro ativo e no máximo 3 adoções). |
| RF08 | Simular a compatibilidade entre um animal e um adotante (pontuação de 0 a 100). |
| RF09 | Registrar uma adoção somente se o adotante estiver apto, o animal estiver disponível e a compatibilidade for de pelo menos 40. |
| RF10 | Ao concluir a adoção, marcar o animal como "adotado" e registrar a adoção no histórico do adotante. |
| RF11 | Se uma etapa da adoção falhar, desfazer o que já foi feito (compensação). |
| RF12 | Cancelar uma adoção: o animal volta a ficar disponível e a adoção sai do histórico do adotante. |
| RF13 | Atualizar, de forma assíncrona, o total de adoções de cada abrigo. |
| RF14 | Gerar um texto de anúncio de adoção para um animal, com IA (opcional). |

---

## 2. Descritivo técnico

### 2.1 Os microsserviços

| Serviço | Pasta | Porta | Banco (só dele) | Função |
|---|---|---|---|---|
| **Abrigos** | `servico_abrigos` | 5001 | `abrigos.db` | Cadastro dos abrigos/ONGs (cidade, capacidade, ativo). Lista os animais de cada abrigo e recebe pela fila os eventos de adoção para manter o `total_adocoes`. |
| **Animais** | `servico_animais` | 5002 | `animais.db` | Cadastro dos animais (espécie, porte, idade, castração, vacina) e do seu status: `disponivel`, `reservado` ou `adotado`. Gera o anúncio com IA. |
| **Adotantes** | `servico_adotantes` | 5003 | `adotantes.db` | Cadastro das pessoas (moradia, quintal, outros pets), regra de aptidão e histórico de adoções de cada uma. |
| **Adoções** | `servico_adocoes` | 5004 | `adocoes.db` | Coordena a adoção: consulta Adotantes e Animais, calcula a compatibilidade, altera os dois serviços, compensa falhas e publica eventos na fila para o Abrigos. |

Cada serviço tem `app.py`, `models.py`, `regras.py`, `rotas.py`, `erros.py` e um `<nome>_helper.py` para cada serviço que ele chama (o "telefone"), igual a Contas e Movimentos. Um serviço **nunca** acessa o banco do outro: guarda só o **id** (ex.: `abrigo_id`, sem ForeignKey) e pergunta por HTTP.

### 2.2 Integrações entre os serviços

```mermaid
flowchart LR
    C([Thunder Client])
    AB["ABRIGOS :5001<br/>abrigos.db"]
    AN["ANIMAIS :5002<br/>animais.db"]
    AD["ADOTANTES :5003<br/>adotantes.db"]
    AO["ADOÇÕES :5004<br/>adocoes.db"]
    IA[("API do Claude<br/>(opcional)")]
    C --> AB & AN & AD & AO
    AN -- "Busca 1: GET abrigo" --> AB
    AB -- "GET animais do abrigo" --> AN
    AO -- "Busca 2: GET adotante apto?" --> AD
    AO -- "GET animal disponível?" --> AN
    AO -- "Alteração: PATCH status" --> AN
    AO -- "Alteração: POST/DELETE histórico" --> AD
    AO -. "evento pela fila (assíncrono)" .-> AB
    AN -. "anúncio" .-> IA
```

| # | Tipo | Quem chama → quem | Rota chamada | Quando acontece |
|---|---|---|---|---|
| 1 | **Busca (GET)** | Animais → Abrigos | `GET /api/abrigos/<id>` | Ao consultar um animal (exibe o abrigo) e ao cadastrar/transferir um animal (abrigo existe, está ativo e tem vaga?). |
| 2 | **Busca (GET)** | Adoções → Adotantes | `GET /api/adotantes/<id>/apto` | Ao registrar ou simular uma adoção: a pessoa está apta? Onde mora? |
| 3 | Busca (GET) | Adoções → Animais | `GET /api/animais/<id>/disponibilidade` | Ao registrar ou simular uma adoção: o animal está disponível? Qual o porte? |
| 4 | Busca (GET) | Abrigos → Animais | `GET /api/animais?abrigo_id=<id>` | Ao consultar `GET /api/abrigos/<id>/animais`. |
| 5 | **Alteração (PATCH)** | Adoções → Animais | `PATCH /api/animais/<id>/status` | Adoção concluída (`adotado`), cancelamento e compensação (`disponivel`). |
| 6 | Alteração (POST/DELETE) | Adoções → Adotantes | `POST /api/adotantes/<id>/adocoes` e `DELETE .../adocoes/<adocao_id>` | Adoção concluída (entra no histórico), cancelamento e compensação (sai do histórico). |
| 7 | Assíncrona (fila) | Adoções → Abrigos | `POST /api/eventos` | Depois de concluir ou cancelar uma adoção, o Abrigos atualiza o `total_adocoes`. |

O exigido no roteiro são **duas buscas** (1 e 2) e **uma alteração** (5); as demais são extras.

**Passo a passo de uma adoção** (`POST /api/adocoes`), como aparece no terminal do Adoções:

1. pergunta ao **Adotantes** se a pessoa está apta (Busca 2);
2. pergunta ao **Animais** se o animal está disponível;
3. calcula a compatibilidade (tabela 2.3) e recusa se for menor que 40;
4. grava a adoção no **próprio banco** como `pendente`;
5. pede ao **Animais** para marcar o animal como `adotado` (alteração);
6. pede ao **Adotantes** para registrar a adoção no histórico (alteração);
7. muda para `concluida` e coloca o evento na **fila** para o Abrigos.

Se o passo 5 ou o 6 falhar, o Adoções **desfaz** o que já tinha feito (devolve o animal para `disponivel` e apaga a adoção pendente) e responde com um erro claro.

### 2.3 Regras de negócio

**Compatibilidade (0 a 100, mínimo 40)**, calculada com dados de dois serviços (o animal e a moradia do adotante):

| Situação | Pontos |
|---|---|
| Ponto de partida | 50 |
| Porte P (qualquer moradia) | +20 |
| Porte M em casa / em apartamento | +15 / +0 |
| Porte G em casa com quintal / casa sem quintal / apartamento | +20 / +0 / **−30** |
| Cachorro e o adotante tem quintal | +10 |
| Gato e o adotante mora em apartamento | +10 |
| Adotante já tem outros pets (experiência) | +5 |
| Animal já castrado | +5 |

Outras regras: o adotante precisa estar ativo e ter menos de 3 adoções; um abrigo inativo ou lotado (animais não adotados ≥ capacidade) não recebe animais; um animal adotado não pode ser removido; o status do animal só muda por caminhos válidos (`disponivel → reservado/adotado`, `adotado → disponivel`).

### 2.4 Tratamento de falhas

| Situação | O que o sistema faz |
|---|---|
| Serviço chamado fora do ar ou lento | O helper usa `timeout` (5 s localmente) e **tenta de novo** até 3 vezes (espera 0,5 s e depois 1 s). Se não der, responde **503** com mensagem clara (ex.: "O serviço de Abrigos está indisponível. Tente mais tarde."). O programa não quebra. |
| Falha no meio da adoção | **Compensação**: o animal volta para `disponivel` e a adoção pendente é apagada. O cancelamento também compensa (o animal volta para `adotado`). |
| Consulta com o outro serviço fora do ar | `GET /api/animais/<id>` responde com os dados do animal, `"abrigo": null` e um `"aviso"`, em vez de falhar. |
| Abrigos fora do ar depois da adoção | A adoção é concluída normalmente; o evento fica `pendente` na fila e é entregue quando o Abrigos volta. |
| Pedido repetido (nova tentativa) | As alterações são seguras para repetir: mudar o status para o mesmo valor não muda nada, o histórico não registra a mesma `adocao_id` duas vezes e o Abrigos ignora evento repetido (`evento_id`). |

Para **demonstrar a compensação**, o Adotantes tem um modo de teste: `PUT /api/simulacao/falha` com `{"ativa": true}` faz o registro no histórico responder 503 (requisições 17 a 21 da coleção).

### 2.5 Comunicação assíncrona (fila de eventos)

O Adoções usa o padrão **Outbox**: ao concluir ou cancelar uma adoção, grava um evento na tabela `Evento` **no mesmo commit** da adoção. Uma thread em segundo plano (`fila.py`) olha a fila a cada 3 s e entrega os eventos pendentes ao Abrigos (`POST /api/eventos`). Quem fez a adoção não espera pelo Abrigos. Se o Abrigos estiver fora do ar, o evento continua `pendente` e é reenviado no ciclo seguinte. Para acompanhar: `GET /api/eventos` no Adoções (fila) e no Abrigos (eventos recebidos). `POST /api/eventos/processar` entrega na hora.

### 2.6 Observabilidade (logs padronizados)

Todos os serviços usam o mesmo formato de log da atividade guiada:

```
[ADOCOES] passo 5: peço ao ANIMAIS para marcar o animal como 'adotado'
[ADOCOES]   >>> ligando para ANIMAIS: PATCH /api/animais/2/status
[ADOCOES]   <<< ANIMAIS respondeu 200
[ADOCOES] passo 6: peço ao ADOTANTES para registrar a adoção no histórico
[ADOCOES]   >>> ligando para ADOTANTES: POST /api/adotantes/2/adocoes
[ADOCOES]   <<< ADOTANTES respondeu 503
[ADOCOES]   ... tento de novo em 0.5 s
[ADOCOES]   >>> ligando para ADOTANTES: POST /api/adotantes/2/adocoes (tentativa 2/3)
...
[ADOCOES] deu errado: devolvo o animal para 'disponivel' e apago a adoção (compensação)
[ADOCOES] recebi POST /api/adocoes -> respondi 503
```

Cada serviço também tem `GET /api/health`.

### 2.7 Integração com IA

`GET /api/animais/<id>/anuncio` gera um anúncio curto de adoção com a **API do Claude** (pacote `anthropic`, modelo configurável em `CLAUDE_MODEL`). É opcional: sem a variável `ANTHROPIC_API_KEY`, ou se a IA falhar, o serviço monta um texto-modelo e informa em `"gerado_por"`.

### 2.8 Rotas

Todas as rotas começam com `/api`. As marcadas com ★ são chamadas por outros serviços.

| Serviço | Rotas |
|---|---|
| Abrigos (5001) | `POST/GET /abrigos` · `GET/PUT /abrigos/<id>` · `PATCH /abrigos/<id>/inativar` · `GET /abrigos/<id>/animais` · ★`GET /abrigos/<id>` · ★`POST /eventos` · `GET /eventos` |
| Animais (5002) | `POST/GET /animais` (filtros `abrigo_id`, `status`, `especie`, `porte`) · `GET/PUT/DELETE /animais/<id>` · `GET /animais/<id>/anuncio` · ★`GET /animais/<id>/disponibilidade` · ★`PATCH /animais/<id>/status` |
| Adotantes (5003) | `POST/GET /adotantes` · `GET/PUT /adotantes/<id>` · `PATCH /adotantes/<id>/inativar` · `GET /adotantes/<id>/historico` · ★`GET /adotantes/<id>/apto` · ★`POST /adotantes/<id>/adocoes` · ★`DELETE /adotantes/<id>/adocoes/<adocao_id>` · `PUT /simulacao/falha` |
| Adoções (5004) | `POST/GET /adocoes` · `GET /adocoes/<id>` (com animal e adotante) · `PATCH /adocoes/<id>/cancelar` · `POST /adocoes/compatibilidade` · `GET /eventos` · `POST /eventos/processar` |

### 2.9 Estrutura do repositório

```
adotapet-microsservicos/
├── servico_abrigos/      (porta 5001)  app.py  models.py  regras.py  rotas.py  erros.py  animais_helper.py
├── servico_animais/      (porta 5002)  app.py  models.py  regras.py  rotas.py  erros.py  abrigos_helper.py  ia_helper.py
├── servico_adotantes/    (porta 5003)  app.py  models.py  regras.py  rotas.py  erros.py
├── servico_adocoes/      (porta 5004)  app.py  models.py  regras.py  rotas.py  erros.py  fila.py
│                                       animais_helper.py  adotantes_helper.py  abrigos_helper.py
├── thunder-client/       coleção e ambientes (Local e Render) do Thunder Client
├── scripts/testar_colecao.py           roda a coleção pelo terminal e confere os status
├── testes.http           os mesmos testes para a extensão REST Client
├── render.yaml           publicação dos 4 serviços no Render
├── requirements.txt
└── README.md
```

Cada pasta de serviço tem o seu próprio `requirements.txt`, para ser publicada sozinha no Render.

---

## 3. Como executar localmente

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / Mac
pip install -r requirements.txt
```

Abra **4 terminais** no VS Code (ative o ambiente em cada um) e ligue um serviço em cada:

| Terminal | Comandos | Deve aparecer |
|---|---|---|
| 1 | `cd servico_abrigos` e `python app.py` | `[ABRIGOS] iniciando na porta 5001...` |
| 2 | `cd servico_animais` e `python app.py` | `[ANIMAIS] iniciando na porta 5002...` |
| 3 | `cd servico_adotantes` e `python app.py` | `[ADOTANTES] iniciando na porta 5003...` |
| 4 | `cd servico_adocoes` e `python app.py` | `[ADOCOES] iniciando na porta 5004...` |

Na primeira execução cada serviço cria o banco na pasta `instance/` e cadastra os **dados de exemplo** (seção 6). Para recomeçar do zero: pare os serviços, apague a pasta `instance` de cada serviço e ligue de novo.

Para usar a IA (opcional), defina a chave antes de ligar o serviço de Animais: `export ANTHROPIC_API_KEY=...` (Linux/Mac) ou `set ANTHROPIC_API_KEY=...` (Windows).

## 4. Como testar

**Thunder Client:** importe `thunder-client/thunder-collection_AdotaPet.json` (Collections → menu → Import) e o ambiente `thunder-client/thunder-environment_AdotaPet-Local.json` (Env → menu → Import), e selecione o ambiente **AdotaPet Local**. A coleção tem uma pasta por serviço (CRUD) e a pasta **5 · Integrações**, com 24 requisições numeradas para rodar **na ordem**, de preferência com os serviços recém-ligados e o banco limpo. Cada requisição confere o status esperado.

| Requisições | O que mostram |
|---|---|
| 01 a 05 | Busca 1 (Animais → Abrigos): animal com o abrigo; cadastro recusado em abrigo inativo e lotado; abrigo com seus animais |
| 06 a 09 | Busca 2 (Adoções → Adotantes/Animais): simulação; adotante inativo; animal já adotado; incompatibilidade |
| 10 a 12 | Alteração: Ana adota o Thor; o Thor fica `adotado` e a adoção entra no histórico da Ana |
| 13 a 16 | Comunicação assíncrona: fila entregue e `total_adocoes` do abrigo atualizado |
| 17 a 21 | Falha simulada: 3 tentativas, compensação (a Mel continua disponível) e nova tentativa com sucesso |
| 22 a 24 | Cancelamento com compensação, adoção detalhada e anúncio com IA |

**Experimento "derrubar um serviço":** pare o Abrigos (Ctrl+C) e repita a requisição 01 (o animal vem com `"aviso"`) e a 04 (erro 503 com mensagem clara). Faça uma adoção: ela é concluída e o evento fica `pendente` em `GET /api/eventos`. Religue o Abrigos e, em até 3 s, o evento é entregue.

**REST Client:** o arquivo `testes.http` tem os mesmos testes, no formato da atividade guiada.

**Pelo terminal:** `python scripts/testar_colecao.py` roda a coleção inteira e mostra `OK`/`XX` para cada requisição (`--pasta Integrações` roda só as integrações).

## 5. Publicação no Render

Siga o Manual do Render da disciplina, criando **um Web Service por pasta** com os valores abaixo (ou use o `render.yaml` em New → Blueprint):

| Serviço | Root Directory | Build Command | Start Command | Variáveis de ambiente |
|---|---|---|---|---|
| adotapet-abrigos | `servico_abrigos` | `pip install -r requirements.txt` | `gunicorn --timeout 120 "app:criar_app()"` | `ANIMAIS_URL` |
| adotapet-animais | `servico_animais` | igual | igual | `ABRIGOS_URL`, `ANTHROPIC_API_KEY` (opcional) |
| adotapet-adotantes | `servico_adotantes` | igual | igual | (nenhuma) |
| adotapet-adocoes | `servico_adocoes` | igual | igual | `ANIMAIS_URL`, `ADOTANTES_URL`, `ABRIGOS_URL` |

- Use a **URL pública** de cada serviço nas variáveis (ex.: `https://adotapet-animais.onrender.com`), sem barra no final.
- Recomendado: `TIMEOUT_SEGUNDOS=20` nos serviços que chamam outros, porque um serviço gratuito "dormindo" demora cerca de 1 minuto para acordar.
- O disco é temporário: a cada reinício os bancos voltam aos dados de exemplo.
- Antes de demonstrar, acorde os 4 serviços (`GET /api/health` em cada um). Depois, ajuste as URLs em `thunder-client/thunder-environment_AdotaPet-Render.json` (ou no ambiente do Thunder Client) e rode a coleção. Pelo terminal: `python scripts/testar_colecao.py --ambiente thunder-client/thunder-environment_AdotaPet-Render.json --timeout 90`.

## 6. Dados de exemplo

| Abrigos (5001) | Animais (5002) | Adotantes (5003) |
|---|---|---|
| 1 Abrigo Patinhas Felizes, Criciúma (cap. 30) | 1 Thor, cachorro G (abrigo 1) | 1 Ana Souza: casa com quintal, tem pets |
| 2 ONG Focinho Amigo, Içara (cap. 15) | 2 Mel, gata P (abrigo 1) | 2 Bruno Lima: apartamento, sem quintal |
| 3 Lar Temporário Esperança, Araranguá (**inativo**) | 3 Paçoca, cachorra M (abrigo 2) | 3 Carla Mendes (**inativa**) |
| 4 Cantinho dos Bichos, Tubarão (cap. 2, **lotado**) | 4 Luna, gata P (abrigo 2) | |
| | 5 Bob, cachorro G (**adotado** pela Ana, adoção 1) | |
| | 6 Pipoca, coelho, e 7 Fumaça, gato (abrigo 4) | |
