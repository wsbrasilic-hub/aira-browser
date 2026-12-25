# Áira Browser — By WS Brasil IC
## CI experimental em Windows, edição limpa

Este repositório proposto contém **somente** a edição limpa do kit de
integração nativa com Gecko. Não contém o código completo do Firefox nem
binários. Nenhuma informação pessoal, atalho pessoal, senha, cookie ou perfil
do navegador será enviada. A edição pessoal permanece fora deste repositório.

### Primeiro passo: validar a fonte real
1. Criar o repositório público de código (somente este diretório, não o kit pessoal).
2. A validação leve inicia no envio inicial e em mudanças relevantes. Também pode ser iniciada em Actions → Áira — CI Windows (piloto) → Run workflow.
3. Escolher **check**, que baixa apenas os arquivos necessários da branch
   oficial release, testa compatibilidade do patch e registra o SHA real.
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
O build Windows está restrito a repositório público; não existe build
pesado automático por push, agendamento ou distribuição automática.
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
