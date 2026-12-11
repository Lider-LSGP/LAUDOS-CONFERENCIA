# Coletas em lote

Uma tela Streamlit para planejamento. O operador informa apenas número inicial, escola(s) e data. Adicione quantas datas precisar à fila (até 50 coletas). A numeração com oito dígitos segue a ordem de inclusão e não reserva números no HSL.

Os PDFs são fichas identificadas como **Planejamento de coleta**, não laudos nem registros de execução. Não há upload de PPTX, PDF ou planilha. O modelo de laudo não é usado na saída. A ficha formata o endereço de modo semelhante ao modelo e omite partes ausentes, sem inventá-las.

## Publicação

Extraia o ZIP e suba os arquivos para a raiz de um repositório GitHub. No [Streamlit Community Cloud](https://share.streamlit.io), selecione o repositório e `app.py`. Em **Advanced settings → Secrets**, configure a chave de nível raiz `GOOGLE_ROUTES_API_KEY` (ou configure a variável de ambiente se estiver rodando localmente). Habilite a Routes API no Google Cloud, configure faturamento e restrinja a chave ao serviço. Não coloque a chave no GitHub. Sem a chave a fila funciona, mas as rotas ficam pendentes. O endereço da escola e o endereço do HSL são enviados ao Google para estimar o trajeto, sem dados da ordem de serviço. A estimativa não inclui trânsito em tempo real.

Localmente: `pip install -r requirements.txt` e `streamlit run app.py`.

## Regras de planejamento

- Sugestões de coleta de 10 em 10 minutos. A entrega inclui duração estimada do percurso e folga de 10 minutos. Uma equipe por dia; a próxima coleta considera o deslocamento de volta do HSL à próxima escola e 10 minutos de atendimento no HSL.
- Entrada no HSL das 08h às 12h ou 13h às 17h, em até 6 horas corridas da coleta. Término entre 24 e 48 horas úteis de expediente. Emissão prevista no dia do término ou próximo dia útil. O PDF indica as alternativas para o início da janela, não uma data oficial.
- Apenas calendário de Vitória de 2026; fim de semana, feriados e janelas fora do calendário sinalizam pendência, sem trocar a data informada. Pontos facultativos e fechamentos específicos do HSL não estão presumidos.

## Cadastro integrado

486 unidades (380 estaduais de 2025 + 106 EMEFs/CMEIs municipais de Vitória). Não é o cadastro completo de todas as escolas do Espírito Santo. A manutenção da base é feita por quem publica o app, em `escolas.csv`; o operador não precisa mexer em planilha. CEP ausente não é inventado; endereço insuficiente ou rota não resolvida vira pendência.

Fontes: [SEDU-ES (CC BY)](https://dados.es.gov.br/dataset/05f98028-92ba-45ca-9210-cb000b03c979/resource/5dd7951a-51c0-40f6-8809-14690b1b69a5), [EMEFs](https://www.vitoria.es.gov.br/seme/escolas-municipais-de-ensino-fundamental), [CMEIs](https://www.vitoria.es.gov.br/seme/centros-municipais-de-educacao-infantil), [calendário 2026](https://www.vitoria.es.gov.br/empreendedor/calendario-de-feriados-do-municipio).
