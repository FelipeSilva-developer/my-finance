# Contas em Dia — Sistema de Gestão Financeira Pessoal

## 1. Visão do Produto
O Contas em Dia é uma plataforma pessoal de controle financeiro completo, com visão consolidada de fluxo de caixa mensal/anual, conciliação de faturas de cartão de crédito parceladas, gestão de contas a pagar, monitoramento de metas patrimoniais e central de liquidação de acordos de dívidas.

## 2. Público-Alvo e Necessidades
- Usuários que necessitam de previsibilidade financeira rigorosa sobre seus vencimentos e compras parceladas.
- Pessoas gerenciando quitação de dívidas e buscando economia real em acordos (Serasa/Acordo Certo).
- Pessoas acumulando patrimônio e acompanhando progresso de metas de investimento.

## 3. Modo de Superfície: Operate
- Foco em escaneabilidade, densidade de dados equilibrada, tabelas legíveis com números tabulares (`font-variant-numeric: tabular-nums`).
- Previsibilidade, rapidez nas ações (toggle de pago/pendente com 1 clique) e feedback imediato.
- Tom: Técnico, sóbrio, direto e sem distrações visuais ou jargões vazios.

## 4. Invariantes
- Precisão decimal com `Decimal(12, 2)` para evitar erros de ponto flutuante em moeda.
- Cada usuário tem seus dados totalmente isolados por `user_id`.
- Design profissional executivo: sem gradientes roxos extravagantes, sem emojis como ícones e sem falsas métricas.
