# Contas em Dia

Controle financeiro pessoal para uso doméstico. Ele reúne contas bancárias, receitas, contas a pagar, cartões de crédito, investimentos e dívidas em um só painel, e mostra o patrimônio líquido e a projeção de caixa dos próximos 90 dias.

O sistema roda em um computador da casa e é acessado pelo navegador, só pela rede local. Ele não foi feito para ficar exposto na internet.

Versão atual: **v12.2**. O histórico completo está na aba **Novidades**, dentro do app.

## O que ele faz

- **Painel:** saldo do período, patrimônio líquido com histórico, alertas de vencimento e de conta no negativo.
- **Contas e carteiras:** saldo real por banco, com transferências entre contas.
- **Movimentações e contas a pagar:** receitas com comprovante anexo e contas parceladas ou únicas.
- **Cartões de crédito:** faturas por mês, limite usado e pagamento debitado da conta escolhida.
- **Investimentos e metas:** aportes, resgates e progresso das metas.
- **Dívidas e acordos:** saldo devedor, parcelas pagas e economia em acordos.
- **Orçamentos por categoria:** alerta aos 80% e aos 100% do limite.
- **Projeção de 90 dias:** saldo previsto mês a mês e simulador de compra.
- **Regras e dados:**
  - regras que categorizam lançamentos sozinhas;
  - importação de extrato em CSV (formato do banco ou formato simples, sem duplicar);
  - exportação dos seus dados em JSON ou CSV.
- **Ferramentas:** juros compostos, 13º proporcional e tabela Price.

## Requisitos

- Windows, com o Python 3 instalado (testado com o 3.12; o comando `py` precisa funcionar).
- As dependências estão em `requirements.txt`.

## Instalação

```powershell
cd my-finance
py -3 -m pip install -r requirements.txt
```

### Primeiro banco de dados

O banco de dados (`financeiro.db`) **não vem no repositório**, porque guarda dados financeiros reais. Numa instalação nova, crie o banco com:

```powershell
py -3 seed_db.py
```

O script cria as tabelas, as categorias padrão e dois usuários de exemplo (`admin` e `felipe`), com dados de demonstração.

> **Atenção:** o `seed_db.py` **apaga todas as tabelas** antes de criá-las. Nunca rode esse script num banco com dados reais.

Depois do primeiro acesso, troque as senhas dos usuários em **Meu perfil**.

## Como rodar

### Só neste computador

Dê dois cliques em `iniciar.bat` ou rode:

```powershell
py -3 run.py
```

Abra **http://127.0.0.1:5005** no navegador.

### Na rede de casa

Assim, outra pessoa da casa acessa pelo celular ou por outro computador.

1. No roteador, reserve um IP fixo para o computador (reserva DHCP).
2. No Windows, marque a rede de casa como **Privada**.
3. Inicie o app passando o IP do computador:
   ```powershell
   iniciar.bat 192.168.0.20
   ```
4. Libere a porta só para a rede de casa. Rode este comando no PowerShell como administrador, trocando a faixa pela da sua rede:
   ```powershell
   New-NetFirewallRule -DisplayName "Contas em Dia (casa)" -Direction Inbound -Protocol TCP -LocalPort 5005 -RemoteAddress 192.168.0.0/24 -Profile Private -Action Allow
   ```
5. Nos outros aparelhos, acesse `http://192.168.0.20:5005` (use o seu IP).

Cuidados:
- **Não faça encaminhamento de porta no roteador.** Assim o sistema não fica acessível pela internet.
- Não use `0.0.0.0` como endereço num computador que se conecta a redes públicas.
- O acesso é por HTTP sem criptografia. Numa rede doméstica de confiança isso é aceitável.

## Configuração

Todas as variáveis de ambiente são opcionais.

| Variável | Para que serve | Padrão |
|---|---|---|
| `MYFINANCE_HOST` | Endereço em que o app escuta | `127.0.0.1` |
| `MYFINANCE_PORT` | Porta | `5005` |
| `SECRET_KEY` | Chave das sessões de login | Gerada uma vez e salva em `instance/secret_key` |
| `SMTP_HOST`, `SMTP_FROM` | Ativam o envio do relatório por e-mail | Envio desativado |
| `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Porta e login do servidor de e-mail | `587`, sem login |

## Onde ficam os dados

| Caminho | Conteúdo | Vai para o git? |
|---|---|---|
| `financeiro.db` | Banco de dados com todos os lançamentos | Não |
| `instance/secret_key` | Chave das sessões | Não |
| `instance/anexos/` | Comprovantes anexados às receitas | Não |

**Backup:** copie o `financeiro.db` (e a pasta `instance/anexos/`, se usar comprovantes) para outro lugar com o app parado. O administrador também pode baixar e restaurar o banco pela tela de **Configuração**. Cada usuário pode exportar os próprios dados em **Regras e dados**.

## Testes

```powershell
py -3 -m pytest -q
```

Os testes usam um banco em memória e não tocam no `financeiro.db`.

## Estrutura

```
app/
  __init__.py        criação do app e configuração
  models.py          tabelas (SQLAlchemy)
  blueprints/        rotas por área (contas, cartões, dívidas, ...)
  services/          regras de negócio (projeção, patrimônio, importação, ...)
  templates/         páginas Jinja; tabs/ tem uma aba do painel por arquivo
  static/            CSS e JavaScript
  releases.py        histórico de versões exibido em Novidades
  version.py         versão atual
tests/               testes automatizados (pytest)
run.py               servidor (waitress)
iniciar.bat          atalho para iniciar no Windows
seed_db.py           cria o banco com dados de exemplo
```

## Limites conhecidos

- **Sem sincronização automática com bancos (Open Finance).** Os lançamentos entram à mão ou por importação de extrato.
- **Sem mudanças de estrutura automáticas no banco.** Se uma versão nova mudar as tabelas, será preciso migrar o banco antes de atualizar.
- **Limite de tentativas de login guardado em memória.** Ele funciona com um processo só do servidor, que é como o app roda.
