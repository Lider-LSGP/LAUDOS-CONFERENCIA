# PPTX em lote — modelo 30995

Selecione escolas do cadastro e uma data de execução; adicione à fila. A data informada vai para o campo de coleta. Gere um ZIP com um PPTX por item, ordenado por data. Não há planejamento, rota, upload de planilha nem upload de modelo. O PPTX base está incorporado. Apenas os 18 trechos originalmente em vermelho são alterados e passam a preto. O conteúdo fixo, inclusive os resultados analíticos, não é adaptado à amostra. Confira os registros e valide com o emissor antes de usar como laudo. O protocolo e demais datas/horas são opcionais na revisão: use apenas dados registrados. Na falta deles, o arquivo recebe o sufixo `para_conferencia` e os campos ficam com PENDENTE ou travessão.

A relação de endereços e a edição ficam dentro do app. Itens com endereço incompleto não são exportados; os demais seguem normalmente. Cadastro inicial: rede estadual de 2025 e rede municipal EMEF/CMEI de Vitória, não todo o ES. Formato: `LOGRADOURO (Nº NÚMERO), - Bairro  -  Cidade - ES - CEP: 00000-000`. A planilha de pendências fornecida junto ao projeto é um retrato inicial; as correções feitas na interface aparecem na relação do próprio app.

## Instalação

Coloque os arquivos do ZIP na raiz de um repositório privado e escolha `app.py` no Streamlit Community Cloud. Mantenha o app privado: o modelo incorpora dados do documento de referência. No Cloud, configure `DATABASE_URL` nos segredos de nível raiz com um PostgreSQL persistente. Sem essa configuração o app usa SQLite (`cadastro.sqlite3` por padrão), que funciona localmente, mas pode ser perdido se o Cloud recriar o disco. Não publique o banco ou credenciais no GitHub. A fila fica na sessão.

Localmente: `pip install -r requirements.txt` e `streamlit run app.py`. `python verificar.py` valida que somente os trechos autorizados mudam no XML e gera a lista inicial de pendências. Nomes mais longos podem quebrar linha no PowerPoint; confira com as fontes originais instaladas.
