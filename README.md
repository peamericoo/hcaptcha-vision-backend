# hCaptcha Vision Backend

Protótipo de API local para localizar um desafio visual em uma imagem ou captura de monitor e pedir ao Gemini uma sugestão de ações. Recebe uma captura enviada pelo cliente ou captura o monitor em que o Chrome estiver aberto.

**Estado:** experimental. A API retorna sugestões de coordenadas e pode executar uma rodada de ações no monitor principal, somente quando `execute` for `true`. Ela **não confirma que um desafio foi aceito**; um cliente ainda precisa observar o resultado no navegador e tratar etapas adicionais. A identificação pode falhar e o modelo pode devolver coordenadas incorretas. O protótipo ainda não foi validado em uma bateria real de desafios de animais.

## Preparação

Python 3.10 ou superior. Crie um ambiente virtual e instale as dependências:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure `GEMINI_API_KEY` e um `BACKEND_TOKEN` privado no ambiente de execução, depois inicie a API apenas na interface local:

```sh
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Nenhuma chave é distribuída com este projeto. O token do backend é independente da chave Gemini. No macOS, `/capture` também depende da permissão de Gravação da Tela para o processo que iniciar a aplicação.

## Interface

Os endpoints protegidos exigem o cabeçalho `Authorization: Bearer <BACKEND_TOKEN>`.

- `POST /capture`: corpo JSON `{"monitor": 1}`. Captura o monitor inteiro e envia a imagem para o Gemini. A saída informa o deslocamento do monitor e as coordenadas em pixels da captura; em telas Retina essas coordenadas não devem ser presumidas como coordenadas de clique do sistema.
- `POST /analyze`: corpo JSON com `image_base64`, contendo uma imagem PNG, JPEG ou WebP. Retorna sugestões de ações em pixels da imagem.
- `POST /solve`: corpo JSON `{"monitor": 1, "execute": false}` para somente obter sugestões; `execute: true` também executa as ações sugeridas com o mouse no monitor principal. Essa opção exige permissões locais de controle e acessibilidade do sistema. A API não controla o foco da janela e não verifica o resultado.
- `GET /health`: estado básico do processo.

Ambos os endpoints de análise retornam `verified: false`: uma predição visual, mesmo que correta, não comprova aprovação pelo hCaptcha. `/capture` transmite a tela inteira ao Gemini; use somente em um monitor apropriado.

Exemplo de análise e execução opcional no monitor principal, após definir as variáveis:

```sh
curl http://127.0.0.1:8000/solve \
  -H "Authorization: Bearer $BACKEND_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"monitor":1,"execute":false}'
```

Para acionar o mouse, altere `execute` para `true`. A resposta informa o número de ações executadas, não se o hCaptcha aprovou a solução.

## Testes

```sh
pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes automatizados são locais e simulam a resposta do modelo; não são testes ao vivo do hCaptcha.
