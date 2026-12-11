"""Histórico de versões exibido na aba Novidades. A mais recente fica primeiro.

As versões 1.0 a 11.2 vêm do histórico do repositório oficial
(github.com/FelipeSilva-developer/my-finance). Commits com o mesmo número de versão
foram agrupados em uma entrada. A 12.0 é a reescrita atual, que passa a ser a base oficial.

Ao lançar uma versão: atualize app/version.py (APP_VERSION) e adicione uma entrada aqui.
"""
from __future__ import annotations

RELEASES: list[dict] = [
    {
        "version": "12.2",
        "date": "2026-12-11",
        "title": "Visão anual mês a mês",
        "items": [
            "A visão anual ganha a tabela Mês a mês, com receitas, contas pagas, aportes e saldo de cada mês, e o total do ano.",
            "Correção: na visão anual, os orçamentos passam a ser comparados com o limite do ano (12 vezes o limite mensal), em vez de acusar estouro por comparar o gasto do ano com o limite de um mês.",
        ],
    },
    {
        "version": "12.1",
        "date": "2026-12-11",
        "title": "Bens no patrimônio, histórico completo e simulador corrigido",
        "items": [
            "Novo cadastro de bens (imóveis e veículos), na aba Investimentos: eles entram no patrimônio líquido pelo valor de mercado, ao lado das dívidas que os financiam.",
            "O gráfico de patrimônio passa a mostrar os dias anteriores, reconstruídos a partir dos lançamentos, em vez de começar vazio.",
            "Transferências, aportes, pagamento de fatura e parcelas de dívidas cadastradas não contam como ganho ou perda no histórico.",
            "Correção no simulador de compra: na virada do ano, escolher janeiro ou fevereiro como mês de início aplicava zero parcelas. Agora a compra cai no mês escolhido.",
        ],
    },
    {
        "version": "12.0",
        "date": "2026-12-09",
        "title": "Reescrita: controle completo, segurança e exportação",
        "items": [
            "Novo nome: Contas em Dia, para acompanhar contas, cartões e dívidas e manter tudo em dia.",
            "Projeto reorganizado em módulos, com testes automatizados, e passa a ser a base oficial de desenvolvimento.",
            "Orçamento por categoria, com alerta aos 80% e aviso de limite estourado.",
            "Patrimônio líquido: saldo das contas, investimentos e a receber, menos dívidas e faturas pendentes, com histórico diário.",
            "Alertas de vencimento nos próximos 3 dias e de saldo negativo nas contas.",
            "Regras de categoria automática, por palavra-chave (ex.: 'ifood' vira Alimentação).",
            "Importação de extrato CSV, sem duplicar lançamentos já existentes.",
            "Detecção de assinaturas e contas recorrentes a partir do histórico.",
            "Anexo de comprovante em receitas (PDF, PNG ou JPG, até 5 MB).",
            "Calculadoras: juros compostos, 13º proporcional e parcela pela tabela Price.",
            "Exportação dos seus dados em JSON e do mês em CSV.",
            "Fatura de cartão paga debita a conta de pagamento escolhida; aporte em investimento debita a conta escolhida, e o resgate credita essa mesma conta.",
            "Correções: o resgate de um investimento não pode mais ser feito duas vezes; a projeção de caixa não conta a receita do mês em dobro; a edição de dívida preserva a negociação.",
            "Entradas inválidas (datas, valores, dias de vencimento) mostram mensagem clara, em vez de falhar.",
            "Backup e restauração do banco ficam restritos a administradores.",
            "Nova interface escura com tema claro disponível, layout responsivo e diálogos acessíveis.",
        ],
    },
    {
        "version": "11.2",
        "date": "2026-09-03",
        "title": "Ícone e cores do app instalado",
        "items": [
            "Ao instalar o app no celular, ele aparece como Meu Controle Financeiro PRO, com ícone novo.",
            "As cores da barra do navegador e da tela inicial do celular passaram a seguir o tema escuro.",
            "O ícone da aba do navegador agora vem do próprio sistema, e não de um serviço externo.",
        ],
    },
    {
        "version": "11.1",
        "date": "2026-09-03",
        "title": "Ajuda sobre renegociação",
        "items": [
            "A Central de Ajuda explica como cadastrar propostas de renegociação com Serasa, Desenrola e bancos.",
            "A busca da Central de Ajuda também encontra termos como acordo, renegociação, desconto e Desenrola.",
        ],
    },
    {
        "version": "11",
        "date": "2026-09-03",
        "title": "Propostas de renegociação",
        "items": [
            "A aba Dívidas aceita propostas de renegociação (por exemplo, Serasa ou banco): valor oferecido, condições, prazo de validade e link.",
            "O painel mostra quantas propostas estão ativas e quanto você pode economizar com elas.",
            "Quando uma dívida é quitada, o sistema registra quanto foi economizado.",
            "Um destaque aparece na aba quando há propostas de renegociação ativas.",
        ],
    },
    {
        "version": "10.0",
        "date": "2026-09-03",
        "title": "Aba Dívidas",
        "items": [
            "Nova aba Dívidas no painel para acompanhar quanto você deve: valor contratado, quanto já pagou e saldo devedor.",
            "Também é possível registrar empréstimos feitos a terceiros e acompanhar quanto já foi devolvido.",
            "Ao abater uma dívida, o saldo diminui e o progresso aparece em porcentagem.",
            "A Central de Ajuda ganhou um card explicando como usar a aba Dívidas.",
        ],
    },
    {
        "version": "9.0",
        "date": "2026-09-03",
        "title": "Acessos na administração",
        "items": [
            "A área de administração mostra a data em que cada conta de usuário foi criada.",
            "Também mostra o último acesso de cada usuário, ou 'Nunca acessou' quando ele ainda não entrou.",
            "O sistema passa a registrar a data e a hora de cada login.",
        ],
    },
    {
        "version": "8.1",
        "date": "2026-09-02",
        "title": "Tema escuro por padrão",
        "items": [
            "O sistema passa a abrir no tema escuro por padrão, igual à tela de entrada; quem preferir o claro pode trocar pelo botão.",
            "O painel ganhou o selo MY FINANCE PRO e o título agora é Painel Financeiro.",
            "As barras de limite de orçamento foram ajustadas para o tema escuro.",
        ],
    },
    {
        "version": "8.0",
        "date": "2026-09-02",
        "title": "Central de Ajuda e perfil",
        "items": [
            "A Central de Ajuda ganhou um visual novo, com campo de busca e cartões por assunto.",
            "A página de perfil mostra um cabeçalho com a inicial do usuário e os dados da conta.",
            "Os cartões de crédito aparecem como cartões virtuais, com nome e limite.",
            "Quem é administrador vê um atalho para as Configurações direto no painel; a tela de administração também foi reorganizada.",
        ],
    },
    {
        "version": "7.2",
        "date": "2026-09-02",
        "title": "Nova tela de entrada",
        "items": [
            "A tela de entrada ganhou um layout dividido em duas partes, com apresentação do sistema.",
            "A parte lateral da entrada mostra os recursos do app: visão consolidada, cartões e faturas, metas e orçamento.",
            "Novos efeitos visuais de fundo e brilho foram aplicados à tela de login.",
        ],
    },
    {
        "version": "7.1",
        "date": "2026-09-02",
        "title": "Nova identidade visual",
        "items": [
            "Nova identidade visual, com fontes novas e fundo com degradê suave.",
            "Alertas e valores na tela ganharam transições suaves.",
            "Cores de destaque (verde, dourado e vermelho) e sombras dos painéis foram ajustadas.",
        ],
    },
    {
        "version": "7.0",
        "date": "2026-06-17",
        "title": "Visual mais leve e PDF novo",
        "items": [
            "Visual mais leve e moderno, com cores e sombras renovadas em todo o sistema.",
            "Ao excluir uma categoria ou um cartão, a confirmação aparece em uma janela própria do sistema.",
            "A lista de cartões pode ser ordenada pelo nome ou pelo limite, e o limite respeita o modo de ocultar valores.",
            "O relatório em PDF ganhou um layout novo, com resumo em cartões e títulos mais claros.",
        ],
    },
    {
        "version": "6.7",
        "date": "2026-06-17",
        "title": "Investimentos no PDF",
        "items": [
            "O PDF do relatório passa a listar os investimentos (aportes) em uma tabela própria.",
            "O resumo do PDF separa o que já foi pago, o que está pendente e o que foi investido, com o saldo consolidado no final.",
            "O resumo do PDF passa a quebrar linha em telas estreitas, deixando os valores mais legíveis.",
        ],
    },
    {
        "version": "6.6",
        "date": "2026-06-17",
        "title": "Ajustes visuais nos simuladores",
        "items": [
            "O Planejador de Orçamento e o Simulador de Aposentadoria ficam com aparência mais limpa, sem o fundo branco nos campos.",
            "Retirado o ícone de calculadora do título do Simulador de Aposentadoria.",
        ],
    },
    {
        "version": "6.5",
        "date": "2026-06-17",
        "title": "Valores negativos e cores dos gráficos",
        "items": [
            "Valores negativos mostram o sinal de menos de forma bem visível em todo o app, como - R$ 100,00.",
            "No PDF, receitas aparecem com sinal de mais, despesas com sinal de menos, e o saldo fica verde ou vermelho conforme o resultado.",
            "Os gráficos usam uma paleta com 35 cores diferentes, para evitar cores repetidas entre categorias.",
        ],
    },
    {
        "version": "6.4",
        "date": "2026-06-17",
        "title": "Cartões no PDF de volta",
        "items": [
            "O PDF passa a incluir os gastos dos cartões de crédito, com o nome do cartão em cada item, em ordem de data.",
            "No modo anual, a tela principal volta a mostrar a comparação de receitas e gastos ao longo do ano, com os gráficos de gastos e receitas do ano.",
        ],
    },
    {
        "version": "6.3",
        "date": "2026-06-16",
        "title": "Gastos de cartão no PDF (desfeita na 6.4)",
        "items": [
            "O relatório em PDF passa a incluir os gastos do cartão de crédito, no mês ou no ano.",
            "O gráfico de distribuição de receitas ganha painel próprio na visão mensal.",
            "A comparação anual de receitas e gastos deixa de aparecer na tela principal.",
            "Esta mudança foi desfeita logo depois e reintroduzida na 6.4.",
        ],
    },
    {
        "version": "6.2",
        "date": "2026-06-15",
        "title": "Confirmações antes de excluir",
        "items": [
            "Antes de excluir categoria, receita, conta, limite do painel ou usuário, o app pede confirmação.",
            "Ao excluir uma categoria, o aviso sugere editar o nome em vez de apagar, para não deixar contas antigas sem categoria.",
            "Ao excluir um usuário, o aviso deixa claro que todos os dados daquela conta serão apagados.",
            "A tela de Meus Cartões ganhou novo título ('Meus Cartões de Crédito'), o botão de voltar leva direto à aba de cartões e o limite aceita valores em reais.",
        ],
    },
    {
        "version": "6.1",
        "date": "2026-06-15",
        "title": "Grupos de categoria editáveis",
        "items": [
            "O administrador pode editar o nome e o grupo de uma categoria de despesa pelo botão de lápis na lista.",
            "A lista de categorias mostra entre parênteses o grupo de cada uma (Essencial, Lazer ou Futuro).",
            "O orçamento automático pode ser aplicado com um clique a partir do painel.",
        ],
    },
    {
        "version": "6.0",
        "date": "2026-06-15",
        "title": "Orçamento inteligente",
        "items": [
            "Categorias de despesa passam a ter um grupo: Essencial, Lazer ou Futuro/Dívidas.",
            "Novo botão 'Aplicar e Salvar Automaticamente' no Orçamento Inteligente, que preenche os limites de cada categoria a partir da sua renda e do perfil escolhido.",
            "O campo de renda aceita valores com formatação em reais, como 5.000,00.",
            "O painel passa a chamar 'Aportes' de 'Investimentos', e o guia de ajuda foi atualizado com as novas regras do orçamento.",
        ],
    },
    {
        "version": "5.4",
        "date": "2026-06-14",
        "title": "Ajustes internos",
        "items": [
            "Ajuste interno na busca de movimentações por mês ou ano na tela principal.",
            "Limpeza de código sem efeito visível para o usuário.",
        ],
    },
    {
        "version": "5.3",
        "date": "2026-06-14",
        "title": "Gráfico de receitas na Visão Anual",
        "items": [
            "O nome do app instalado no celular passou a ser 'Meu Controle Financeiro'.",
            "A Visão Anual mostra um gráfico de distribuição das receitas.",
            "O Planejador de Orçamento Inteligente aparece só na visão mensal.",
        ],
    },
    {
        "version": "5.2",
        "date": "2026-06-14",
        "title": "PDF e filtros de período",
        "items": [
            "O filtro de mês e de ano dos lançamentos foi reescrito para mostrar os valores de forma mais confiável.",
            "A Visão Anual ganhou um gráfico comparativo de receitas e despesas.",
            "O botão de PDF também aparece na Visão Anual.",
            "O relatório em PDF passou a usar 'Saldo do Período', inclui os cartões nas saídas e tem textos em português do Brasil.",
        ],
    },
    {
        "version": "5.1",
        "date": "2026-06-14",
        "title": "Textos em português e modo escuro mais legível",
        "items": [
            "Textos do app revisados para português do Brasil, como 'Nome de Usuário', 'Nova Senha' e 'Gerenciar Cartões'.",
            "A mensagem de login incorreto agora diz 'Usuário ou senha incorretos'.",
            "No modo escuro, os textos ficaram mais claros e fáceis de ler.",
            "A tela de administração ganhou o botão Sair ao lado de Voltar.",
        ],
    },
    {
        "version": "5.0",
        "date": "2026-06-14",
        "title": "Aba de receitas e guia reescrito",
        "items": [
            "As receitas ganharam uma aba própria, deixando a Visão Geral mais focada nos gráficos.",
            "O guia de ajuda foi reescrito, com explicação do Orçamento Inteligente e de cada aba.",
            "O topo da tela foi ajustado para caber melhor no celular, com os botões de Perfil e Sair organizados.",
            "Partes internas do código foram reorganizadas, sem mudança visível para você.",
        ],
    },
    {
        "version": "4.0",
        "date": "2026-06-13",
        "title": "Visual simplificado e administração",
        "items": [
            "Visual do app reorganizado, com estilos mais simples.",
            "As abas ficaram com nomes mais curtos: Cronograma, Cartões e Metas.",
            "No celular, o zoom com dois dedos foi desativado.",
            "Na tela de administração, as categorias de despesa ganharam um campo próprio, e o botão 'Sair do Sistema' virou 'Voltar'.",
        ],
    },
    {
        "version": "3.1",
        "date": "2026-06-13",
        "title": "Ajuste no perfil",
        "items": [
            "O botão do perfil no topo passou a se chamar 'Meu Perfil'.",
            "Ajuste pequeno de texto, sem outras mudanças visíveis.",
        ],
    },
    {
        "version": "3.0",
        "date": "2026-06-13",
        "title": "Relatório do mês, assinaturas e modo escuro",
        "items": [
            "Novo modo escuro, com fundo escuro e textos legíveis nas telas.",
            "Novo botão 'Baixar PDF' no painel do mês, para salvar o resumo do mês.",
            "Novo tipo de lançamento: Assinatura Mensal (Contínua), para gastos que se repetem todo mês.",
            "O campo de data do lançamento passou a se chamar 'Vencimento Inicial'.",
            "O PDF do mês traz a lista de receitas e despesas e o saldo do período.",
            "Assinaturas criam automaticamente lançamentos mensais para os próximos 5 anos.",
            "Nova tela de Perfil para trocar o nome de usuário e a senha.",
            "Foi definido um tempo limite de sessão de 30 minutos.",
            "Valores digitados com ponto e vírgula, como 1.500,00, passam a ser reconhecidos corretamente.",
            "O ícone do app aparece na aba do navegador e ao instalar o app.",
            "Novo relatório consolidado do mês, com total de receitas, despesas e saldo, pronto para imprimir.",
            "O relatório lista as entradas e as contas a pagar do mês, mostrando se cada conta está paga ou pendente.",
            "A janela de impressão abre sozinha ao abrir o relatório.",
        ],
    },
    {
        "version": "2.1",
        "date": "2026-06-13",
        "title": "Contato de suporte",
        "items": [
            "A página de ajuda passa a mostrar apenas o contato de suporte pelo WhatsApp; o e-mail foi retirado.",
            "Uma observação técnica que aparecia no fim da página de ajuda foi removida.",
        ],
    },
    {
        "version": "2.0",
        "date": "2026-06-13",
        "title": "Guia de uso e botão de ajuda",
        "items": [
            "Nova página 'Guia Rápido de Uso', com explicações sobre a visão geral, orçamentos, cronograma, cartões de crédito e patrimônio e metas.",
            "O guia explica como lançar contas parceladas, dar baixa em pagamentos e como a fatura virtual do cartão marca as despesas do mês como pagas.",
            "Um botão redondo com '?' aparece no canto da tela para quem está logado e leva direto ao guia de uso.",
            "Visual da página de ajuda organizado em blocos separados por seção.",
            "A data de registro das movimentações continua usando o horário de Brasília.",
        ],
    },
    {
        "version": "1.2",
        "date": "2026-06-13",
        "title": "Horário de Brasília e conexões",
        "items": [
            "As datas de hoje passam a seguir o horário de Brasília, então as movimentações são registradas no dia certo.",
            "Menos telas de erro por conexões antigas com o banco de dados, pois o app passa a checar e renovar essas conexões automaticamente.",
        ],
    },
    {
        "version": "1.1",
        "date": "2026-06-12",
        "title": "Ajustes de nome e organização",
        "items": [
            "O nome do app no título da página passa a ser grafado como 'Controle Financeiro'.",
            "Ajustes internos de organização do código, sem mudança visível para o usuário.",
        ],
    },
    {
        "version": "1.0",
        "date": "2026-06-11",
        "title": "Primeira versão",
        "items": [
            "Login por usuário e senha, com painel para acompanhar receitas e despesas por mês ou no ano inteiro.",
            "Cadastro de cartões de crédito com limite, dia de fechamento e dia de vencimento.",
            "Área de administração para cadastrar usuários e categorias de despesa.",
            "Pode ser instalado na tela inicial do celular, como um aplicativo.",
        ],
    },
]
