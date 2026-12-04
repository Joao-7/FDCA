# Projeto FDCA - Fila Digital do Centro de Aprendizagem 

Este projeto é uma aplicação web desenvolvida como trabalho prático para a disciplina de **Programação para Internet**. O objetivo do sistema é modernizar, organizar e gerenciar o atendimento dos alunos no Centro de Aprendizagem através de uma **Fila Digital**.

---

## Como rodar o projeto no seu computador

Como as dependências do ambiente virtual (`.venv`), as senhas (`.env`) e o banco de dados (`db.sqlite3`) estão protegidos no `.gitignore`, siga os passos abaixo para recriar o ambiente do zero.

### 1. Clonar o repositório
Abra o seu terminal e clone o projeto:
```bash
git clone https://github.com/Joao-7/FDCA.git
cd FDCA
```

### 2. Criar e Ativar o Ambiente Virtual (.venv)
Crie um ambiente isolado para não conflitar com outras versões do seu PC:

*   **Windows (PowerShell):**
    ```powershell
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    ```
*   **Linux / macOS:**
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

### 3. Instalar as Dependências
Com a `(.venv)` ativa no terminal, instale todos os pacotes necessários de uma só vez:
```bash
python -m pip install -r requirements.txt
```

### 4. Entrar na pasta do projeto Django e configurar o `.env`
O arquivo `manage.py` fica dentro da pasta `projeto_fdca`. Entre nela: **todos os comandos dos próximos passos devem ser rodados de dentro dessa pasta.**
```bash
cd projeto_fdca
```
1. Nessa pasta você encontrará o arquivo `.env.example`.
2. Faça uma cópia dele e renomeie o novo arquivo para **`.env`**.
3. Abra o arquivo `.env` e preencha com as suas chaves locais:
   ```text
   SECRET_KEY=sua_chave_secreta_aqui
   DEBUG=True
   ```

### 5. Criar o Banco de Dados e as Tabelas
Execute as migrações para o Django criar o arquivo `db.sqlite3` e estruturar o banco de dados:
```bash
python manage.py migrate
```

### 6. Criar os dados de teste (turma, contas e atendimentos de exemplo)
O login do sistema usa **matrícula e senha**. Como o banco de dados não vai para o repositório, ele começa vazio. Rode o comando abaixo para criar contas de teste:
```bash
python manage.py criar_dados_teste
```
Contas criadas (senha de todas: `fdca@2026`):

| Perfil | Matrícula |
|---|---|
| Professor | `1001` |
| Aluno | `2001` |
| Aluno2 | `2002` |
| Aluno3 | `2003` |

> Um superusuário do Django (`createsuperuser`) acessa apenas o `/admin`, não o site. O comando é opcional.

### 7. Iniciar o Servidor
Agora é só dar o play no sistema:
```bash
python manage.py runserver
```
Abra o seu navegador e acesse: `http://127.0.0.1:8000`

---

## Segurança e Repositório Público

Este repositório está configurado seguindo as boas práticas de segurança:
*   A **`SECRET_KEY`** e as configurações de **`DEBUG`** são carregadas dinamicamente via arquivo `.env`.
*   Arquivos sensíveis e pesados como `.env`, `.venv/` e `db.sqlite3` são ignorados automaticamente pelo Git e **nunca** serão expostos publicamente.