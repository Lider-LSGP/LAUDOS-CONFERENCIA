# Coletas em lote • modelo 30995

Interface em uma tela: pesquise escolas, selecione a data e inclua na fila. A fila é ordenada por data de execução antes da geração; em datas iguais, mantém a ordem de inclusão. A numeração interna é sequencial, sem imitar protocolos do HSL. O ZIP contém fichas de planejamento e, nos itens sem pendência, PPTX de teste no modelo 30995. Em cada PPTX, apenas os trechos originalmente vermelhos são preenchidos e passam a preto, e o campo do protocolo diz TESTE. Não são laudos nem registros de execução. A interface também fornece o modelo marcado e um exemplo fictício, sem depender da API de rotas.

## Instalação e persistência

1. Extraia o ZIP e coloque os arquivos na raiz de um repositório privado. Configure o app como privado, pois o modelo contém os dados do relatório de referência. No Streamlit Community Cloud selecione `app.py`.
2. Configure `DATABASE_URL` nos segredos de nível raiz do Streamlit com a conexão de um PostgreSQL persistente, ou como variável de ambiente. Use SSL conforme o provedor. O banco cria a tabela `coleta_counter` no primeiro uso. Mantenha o mesmo banco entre atualizações e faça backup. Não publique credenciais.
3. Configure `GOOGLE_ROUTES_API_KEY` nos segredos de nível raiz (ou variável de ambiente) para planejamento automático. A API usa endereços e estima percurso de carro sem trânsito. Sem chave, os itens ficam pendentes, mas o exemplo fictício continua disponível.
4. Localmente: `pip install -r requirements.txt` e `streamlit run app.py`. Sem PostgreSQL, usa SQLite local no arquivo `contador.sqlite3` (ou caminho `CONTADOR_DB`). Esse modo não garante persistência no Community Cloud após recriação da instância.

A referência inicial padrão é `00030995` (último configurado: `00030994`). O operador pode editar o último número na interface; reduzir o valor não reutiliza referências reservadas. Só gerar ZIP avança o contador, inclusive para fichas com pendências; apenas calcular horários ou baixar o mesmo ZIP não avança. Fila e ZIP atual ficam na sessão; só o contador fica no banco. Use o banco de uma única operação e restrinja o acesso à interface.

## Modelo e cadastro

`modelo.pptx` é o arquivo marcado utilizado para este mapeamento. Não substitua sem revisar o mapeamento e o hash. Use PowerPoint com as fontes originais e confira nomes/endereços longos antes de exportar para PDF. O projeto inclui uma base inicial com 486 unidades (rede estadual e EMEFs/CMEIs de Vitória), que não cobre todo o estado; o calendário integrado cobre Vitória em 2026. Horários são estimativas e o conteúdo fixo do modelo é meramente ilustrativo na prévia.

Fontes: [SEDU-ES](https://dados.es.gov.br/dataset/05f98028-92ba-45ca-9210-cb000b03c979/resource/5dd7951a-51c0-40f6-8809-14690b1b69a5), [EMEFs](https://www.vitoria.es.gov.br/seme/escolas-municipais-de-ensino-fundamental), [CMEIs](https://www.vitoria.es.gov.br/seme/centros-municipais-de-educacao-infantil), [calendário de Vitória](https://www.vitoria.es.gov.br/empreendedor/calendario-de-feriados-do-municipio).

`python testar.py` testa o exemplo e a sequência local usando banco temporário. Não depende de Google Routes ou PostgreSQL.
