# Diretrizes de Design: Contas em Dia (Tema Slate Fintech / Operate)

## 1. Princípios de Direção de Arte
- **Superfície**: Modo *Operate*. Painéis escuros de alta legibilidade, contraste estruturado e foco em dados financeiros.
- **Tipografia**: Família sans-serif refinada (`Inter` / `system-ui`) com suporte a algarismos tabulares para colunas numéricas de valores monetários.
- **Cores**: Base neutra escura em OKLCH com acentos semânticos de alta clareza (verde para receitas/economias, coral para despesas/atrasos, azul cobalto para interações primárias e ouro para alertas).

## 2. Tokens de Design (OKLCH)
- **Fundo e Superfícies**:
  - `--color-paper`: `oklch(14% 0.012 245)` (fundo geral profundo)
  - `--color-paper-subtle`: `oklch(18% 0.015 245)` (tabelas, barras e cabeçalhos secundários)
  - `--color-card`: `oklch(20% 0.018 245)` (cartões e contêineres modulares)
  - `--color-card-border`: `oklch(28% 0.02 245)` (linhas divisórias nítidas)
- **Tipografia e Textos**:
  - `--color-ink`: `oklch(96% 0.005 245)` (texto primário de alta legibilidade)
  - `--color-ink-muted`: `oklch(70% 0.012 245)` (rótulos e metadados)
- **Semântica Financeira**:
  - `--color-positive`: `oklch(68% 0.16 148)` (receitas e metas batidas)
  - `--color-negative`: `oklch(65% 0.19 25)` (despesas e débitos)
  - `--color-warning`: `oklch(75% 0.16 75)` (alertas e pendências)
  - `--color-accent`: `oklch(58% 0.18 245)` (ação primária cobalto)
  - `--color-focus`: `oklch(68% 0.2 245)`

## 3. Invariantes Técnicas
- Todas as cores declaradas em `:root`.
- `:focus-visible` em todos os elementos interativos.
- Valores monetários com `font-variant-numeric: tabular-nums`.
- Zero gradientes roxo-para-azul de IA, zero emojis decorativos em botões/títulos.
