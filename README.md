# Conferência de laudos — modelo 30995

Aplicativo para preparar arquivos para revisão, a partir de registros confirmados. Não emite ou autentica laudos do laboratório. O PPTX de referência vem integrado como `modelo.pptx`; não há upload de modelo. Não substitua nem salve novamente esse arquivo sem remapear os campos e atualizar o hash. A OS não acompanha o projeto. Mantenha o repositório e o app privados, pois o modelo contém conteúdo do relatório de referência.

## Publicação manual

1. Extraia o ZIP e envie os arquivos para a raiz de um repositório **privado** no GitHub. O único PPTX necessário é o modelo integrado. Não faça commit de OS ou de relatórios gerados.
2. No Streamlit Community Cloud (https://share.streamlit.io), selecione repositório, branch e `app.py`. Restrinja o acesso ao app ou rode localmente se o tratamento dos documentos na nuvem não for autorizado.
3. Para rodar localmente, instale as dependências com `python -m pip install -r requirements.txt` e execute `streamlit run app.py`. O PDF experimental exige o executável `libreoffice` no PATH; no Cloud ele é instalado por `packages.txt`. Não é necessário para gerar PPTX.

## Uso

- Selecione o município e a escola no cadastro integrado. A base inicial contém 380 unidades estaduais ativas (registros SEDU de 2025, deduplicados por INEP) e 106 EMEFs/CMEIs de Vitória. Não abrange todas as redes e escolas do estado. Campos ausentes, como CEP no cadastro municipal, exigem conferência; não são inventados. Na barra lateral, envie opcionalmente o PDF digitalizado ou um cadastro complementar. O PDF pode ser folheado para transcrição manual. O cadastro aceita `cliente,amostra,logradouro,numero_end,bairro,cidade,cep`. Há um modelo de CSV na interface. Em lote, informe os campos de endereço na própria planilha. O valor `numero_end` preenche apenas a parte entre “(Nº ” e “), - ”.
- Preencha as datas em DD/MM/AAAA e as horas em HH:MM. Informe as cinco datas de término na ordem de cima para baixo do modelo e as respectivas horas reais. Estas horas são usadas para validação, mas não são impressas. O PDF só mostra datas nesses campos. Campos pretos, incluindo a máscara do CNPJ, as condições e os resultados, não são preenchidos. Não use um modelo com resultados fixos que não correspondam à amostra.
- Digite o primeiro número do lote; a sequência aumenta de um em um, com oito dígitos, na ordem das linhas. O app não faz reserva de números entre lotes ou usuários.
- Escolha PPTX para exportar no PowerPoint, ou PDF experimental pelo LibreOffice. A exportação não valida assinaturas. Para máxima fidelidade, abra o PPTX com as fontes originais instaladas, confira os campos para detectar quebras de linha e exporte pelo PowerPoint. A limitação vale especialmente para nomes e endereços longos.

## Regras de agenda

O calendário inicial inclui os feriados nacionais e municipais indicados pela Prefeitura de Vitória para 2026; confirme fechamentos do HSL e acrescente exceções na interface. Pontos facultativos não são presumidos; anos fora de 2026 são bloqueados. A entrada deve ocorrer em dia útil, entre 08:00–12:00 ou 13:00–17:00, respeitando o tempo mínimo de deslocamento e o máximo de 6 horas corridas desde a coleta. Cada término deve ocorrer no expediente, entre 24 e 48 horas úteis desde a entrada; a emissão deve ocorrer no dia do último término ou no próximo dia útil. A aba Planejamento calcula janelas, nunca preenche o laudo com horários estimados. A hora planejada de coleta é oferecida em passos de 10 minutos. A rota até o HSL tem link de conferência no Google Maps e estimativa opcional via Google Routes API, sem trânsito, quando `GOOGLE_ROUTES_API_KEY` está configurada como variável de ambiente (ou segredo de nível raiz no Streamlit Cloud). Restrinja a chave à Routes API e configure limites e faturamento no Google Cloud. Sem chave, consulte o mapa e informe os minutos manualmente. A duração estimada é apenas para planejamento; confirme a origem e o destino. A consulta envia os endereços ao Google, não a OS.

Fontes para validação do cadastro e calendário:
- https://dados.es.gov.br/dataset/05f98028-92ba-45ca-9210-cb000b03c979/resource/5dd7951a-51c0-40f6-8809-14690b1b69a5 (SEDU-ES; CC BY)
- https://www.vitoria.es.gov.br/seme/centros-municipais-de-educacao-infantil
- https://www.vitoria.es.gov.br/seme/escolas-municipais-de-ensino-fundamental
- https://www.vitoria.es.gov.br/empreendedor/calendario-de-feriados-do-municipio

## Teste local

`python test_motor.py caminho/do/modelo.pptx` verifica a integridade do conteúdo fixo e a conversão experimental; requer LibreOffice.
