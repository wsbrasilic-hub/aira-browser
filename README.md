# Áira Browser — By WS Brasil IC
## CI experimental em Windows, edição limpa

### Áira 8.4 RC — Performance & Access (piloto, não distribuição final)
- Preserva o app ID, perfil do administrador e revisão do motor 8.3. O modo
  Econômico usa 1 processo pré-alocado e desliga o pré-carregamento de nova
  aba. Equilibrado usa 2 e Desempenho usa 3+pré-carregamento. Nenhum limite
  artificial, desativação de GPU, sandbox, isolamento de sites, áudio,
  notificações ou WebRTC. A economia real deve ser medida no Windows.
- Identidade nos processos e no indicador de páginas internas independente
  de traduções instaladas. O token compatível Firefox continua na rede, assim
  como licenças, avisos e referências legítimas ao motor. Atualizações ainda
  manuais e sem assinatura pública de confiança.
- O instalador cria um marcador; na primeira abertura, antes de XPCOM,
  solicita criação e confirmação de usuário e senha administrador. Não há
  usuário/senha predefinidos no código ou no repositório. O diálogo nativo do
  Windows é identificado como Áira Browser/WS Brasil IC.
- Menu Áira: Cadastrar colaborador, Redefinir senha de colaborador, Alterar
  minha senha, Sair e bloquear. A autenticação local usa salt aleatório e
  PBKDF2-HMAC-SHA256 (600.000 iterações) com verificador no Gerenciador de
  Credenciais do Windows, sem guardar a senha; três tentativas por abertura.
  Administrador preserva o perfil padrão; colaborador recebe caminho aleatório
  distinto e não aceita parâmetros arbitrários de perfil na abertura.
  Troca de perfil exige encerrar a sessão anterior; remoting normal usa o
  caminho do perfil. Perfis antigos não são apagados. O administrador pode
  redefinir senha do colaborador mantendo o perfil. Se perder a senha do
  administrador, não há senha mestra ou recuperação automática.
- Em Personalizar: encerramento normal por inatividade de 15/30/60 min,
  desativado por padrão para não interromper WhatsApp; confirmações nativas
  podem impedir o encerramento. Notificações param se o navegador fechar.
- **Limite de segurança:** contas lógicas no mesmo usuário Windows não são
  fronteira de segurança: quem possui acesso à conta Windows, arquivos,
  Credential Manager, processos, outro navegador ou instalação portátil pode
  contornar a proteção e ler dados locais, inclusive cookies. Não é criptografia
  de perfil nem substitui usuários Windows separados/ACLs. Não use para dados
  sensíveis sem essa separação. Não é controle de acesso corporativo ou
  licença remota. O bloqueio completo deve ser validado presencialmente.
- O build executa teste Windows do mesmo código C++ (credenciais sintéticas,
  hash correto/incorreto, perfil aleatório, reset de senha e sessão ativa) e o
  smoke de Gecko sobre pacote não instalado, para preservar a automação sem
  introduzir uma senha de teste no executável. O instalador e o diálogo
  interativo ainda exigem homologação separada, inclusive sessão, troca de
  usuário, Windows 10, esquecimento de senha e compatibilidade real. Não há
  atualização automática nem assinatura pública nesta candidata.

### Áira 8.3 RC — candidata à distribuição, não é uma versão de produção
- Base 8.2.2 preservada integralmente no motor e na identidade do perfil, em
  branch separada. O usuário confirmou WhatsApp Business, envio de áudio e
  notificações na 8.2.2; a 8.3 precisa repetir sua homologação.
- Menu nativo com glifo da Áira nos temas padrão, mantendo o menu Gecko,
  estados, indicadores, permissões e aparência de temas personalizados e
  janelas privadas. Nova aba com painel recolhível, espaços, temas claro,
  escuro e violeta, atalhos e acesso à central de atualizações manual.
  O painel personalizado existe somente na página inicial; durante a
  navegação o usuário pode usar os recursos de barra lateral nativos.
- O painel e o tema da página inicial são preferências locais. O modelo
  aceita backups e preferências 8.2.2 sem apagar atalhos; o violeta é
  persistido como tema escuro com paleta opcional para permitir rollback. A edição limpa
  inicia sem dados pessoais; a edição personalizada usa importação local.
- O gerenciamento de recursos utiliza as páginas nativas about:processes
  e about:unloads; não há limitador artificial de RAM/CPU. Nenhum código
  altera autenticação, UA compatível, hardware, APIs Web ou sandbox.
- Central manual aponta para Actions, sem download ou execução automática.
  O verificador nativo exige confirmação da tela pública de login do
  WhatsApp; falha ou resultado inconclusivo bloqueia o artefato.
- Antes de uma versão estável: revisão de segurança da revisão Gecko usada,
  política contínua de correções, assinatura Authenticode verificável,
  canal autenticado próprio de atualização, licenças, instalação/upgrade
  com backup, Google, WhatsApp completo, câmera, chamadas e operação da loja.
  A RC não resolve esses requisitos por si só. Não distribuir em produção.


### Piloto 8.2.2 — identidade Áira e compatibilidade Gecko
- Base direta do commit de navegação 8.1 aprovado, usando a mesma revisão
  Gecko `e23cd165345170b3e6c355b50937a8b0247c94d6`. Esta fixação é apenas
  para reproduzir o piloto visual; versões futuras devem incorporar correções
  de segurança upstream atualizadas.
- Folha de estilo integrada à janela nativa: violeta e neutros nas abas e
  barra, preservando o tema nativo escolhido, temas instalados, alto contraste,
  janelas privadas, indicadores e comportamento original.
- Nova página inicial branca por padrão, com tema escuro de alto contraste,
  marca única, busca, atalhos compactos e personalização. O tema da página
  inicial e o tema nativo das abas podem ser configurados separadamente.
- A configuração 8.2 com o token adicional Aira não resolveu a página de
  navegador incompatível no teste do usuário. A 8.2.2 usa a opção oficial de
  compilação `imply_option("MOZ_APP_UA_NAME", "Firefox")` em
  `browser/moz.configure` do motor Firefox/Gecko para emitir o
  formato padrão de compatibilidade, com a versão real da compilação.
  Sites verão o token Firefox, sem o token adicional Aira. O nome visual,
  instalador, identidade do aplicativo, perfil e remoting continuam Áira.
  Nenhum override de UA, motor ou versão falsos, nem alteração de autenticação
  ou permissões. A compatibilidade com serviços externos depende de teste.
  A verificação nativa compara cabeçalho HTTP e navigator.userAgent, verifica
  a versão real do motor e a identidade própria separadamente.
- O piloto 8.2.1 falhou na configuração (a origem mozconfig não é permitida).
  Na 8.2.2 o projeto declara o valor por imply_option, conforme exigido
  pelo código upstream; o configure real precisa emitir esse valor em
  config.status.json antes da compilação completa.
- O teste local do perfil e o teste Windows do pacote incluem o novo CSS,
  os temas, o endereço, navegação HTTP/HTTPS e a identificação do motor
  no cabeçalho e em navigator.userAgent. A tentativa de acessar a página
  pública do WhatsApp, sem login, registra rejeição explícita ou resultado
  inconclusivo em caso de indisponibilidade. Nenhum QR code é coletado.
- O painel visual da página inicial também é testado em um navegador
  de referência; esse teste não substitui a homologação Gecko.

O piloto 8.2.2 usa os mesmos identificadores do Áira 8.1 e mantém o modelo
de preferências e formato de backup existentes. Não substitua instalações
operacionais até completar a homologação e ter backup dos dados.

Este repositório proposto contém **somente** a edição limpa do kit de
integração nativa com Gecko. Não contém o código completo do Firefox nem
binários. Nenhuma informação pessoal, atalho pessoal, senha, cookie ou perfil
do navegador será enviada. A edição pessoal permanece fora deste repositório.

### Primeiro passo: validar a fonte real
1. Criar o repositório público de código (somente este diretório, não o kit pessoal).
2. A validação leve inicia no envio inicial e em mudanças relevantes. Também pode ser iniciada em Actions → Áira — CI Windows (piloto) → Run workflow.
3. Escolher **check**, que baixa apenas os arquivos necessários da branch
   oficial, fixa a revisão validada deste piloto, testa o patch e registra o SHA.
   Se um marcador divergir, não contornar a falha: ajustar o patch e testar.
4. Somente após aprovação do check, escolher **build**. Revalida a fonte,
   usa o SHA daquela execução, baixa MozillaBuild, compila e empacota de
   forma nativa no runner Windows. Parará antes de compilar caso o runner
   não tenha 40 GB livres. O build pode ultrapassar o limite do runner;
   não há garantia de que a infraestrutura gratuita suporte a compilação.
5. Se terminar com sucesso, baixar o artifact de piloto na página da execução,
   não em Releases. Contém EXE completo, manifesto, modificações e SHA-256.

Não colocar chaves, tokens, senhas, certificados ou configurações pessoais
no repositório. Não usar runners pagos, larger runners ou máquina da loja.
O build Windows está restrito a repositório público. O build pesado exige
disparo manual ou o commit de piloto explicitamente autorizado; não há
agendamento, distribuição ou atualização automática.
O GitHub documenta uso gratuito de runners padrão públicos, mas os limites
de recursos e armazenamento devem ser conferidos antes do primeiro build.
O perfil de uso do GitHub pode ter outras cobranças independentes deste fluxo.

### Verificação e status
O piloto 8 foi compilado em Windows, mas apresentou falhas de navegação e
persistência. O diagnóstico nativo encontrou atores e inicialização de sessão
indisponíveis devido ao registro app-startup incompatível com o ID próprio.
A revisão 8.1 corrige o registro do aplicativo e acrescenta persistência de
preferências com um ator limitado a about:aira; o modo privado não grava.
O build só disponibiliza um novo piloto se o teste nativo (armazenamento,
JavaScript, barra e HTTPS) passar. Não equivale à homologação de produção:
Google, WhatsApp, dispositivos, migração, atualização e segurança exigem
verificação adicional. O runner pode ter menos espaço que o requerido.

### Segurança
O instalador é apenas um piloto não assinado, sem canal de atualização
autenticado próprio. Não instalar em máquinas operacionais, não usar contas
reais e não distribuir a clientes. Antes da produção, homologar a ferramenta,
permissões, Google, áudio/câmera, migração, notificação, navegador guest e
atualizações de segurança; implementar o canal próprio e assinatura do binário.
Os atalhos pessoais passam a ser configurados localmente após a instalação
ou importados de backup autorizado. O piloto não implementa conta mestre,
sync, isolamento de visitantes nem proteção adicional específica do Áira.

### Licenças e referência
Firefox é disponibilizado sob MPL-2.0 e licenças de terceiros; o kit preserva
avisos do upstream. O manifesto e as alterações permitem identificar o código
correspondente; antes de distribuir, revisar todas as obrigações, avisos e marcas.
A interface e identidade Áira são distintas. Não é uma extensão.
- https://source.firefox.dev/docs/setup/windows_build.html
- https://source.firefox.dev/docs/browser/installer/windows/installer/InstallerBuild.html
- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://www.mozilla.org/en-US/MPL/2.0/

