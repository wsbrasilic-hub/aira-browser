# Áira Browser — assinatura interna da WS Brasil IC

**Sem custo, apenas teste interno.** Não é assinatura pública ou homologação de produção.

## No computador Windows escolhido para assinar

1. Baixe o [ZIP original da compilação 8.3 RC](https://github.com/wsbrasilic-hub/aira-browser/actions/runs/52004589515/artifacts/17940835664). Não extraia nem recompacte esse ZIP.
2. Baixe `Assinar-Aira-8.3.ps1` deste diretório. Leia o arquivo e confirme a origem no repositório oficial antes de executar.
3. Use o Windows PowerShell 5.1 com o usuário comum que ficará responsável por assinar nossos testes. No Explorador, clique com o botão direito no arquivo e escolha **Executar com PowerShell** (se as políticas locais permitirem).
4. Selecione o ZIP original no seletor e confirme a assinatura de teste interno. Não é necessário executar o navegador, instalar certificado de confiança ou conceder privilégios de administrador.
5. A pasta de saída fica ao lado do ZIP. Abra o relatório JSON e confira o estado Authenticode e o titular. Não instale em máquinas operacionais.

Se o Windows bloquear a execução do script, não desative SmartScreen, Defender ou a política de execução. Solicite orientação para verificar o arquivo e seguir a política do computador.

O ZIP deve ter SHA-256 `5619614f5db0aca4f9c144f290c609192a778de9146f82f419e34c299c3eb82e`, registrado no GitHub Actions. Arquivo original divergente é recusado. A verificação interna do manifesto também é obrigatória.

## O que é gerado

- Cópia do instalador original, sem alteração;
- EXE instalador com Authenticode de teste interno, assinado com SHA-256;
- Certificado **público** CER e relatório de integridade, identidade e validade;
- Chave privada RSA 3072 não exportável, no repositório pessoal de certificados do usuário Windows. Nenhum PFX, senha ou chave privada é enviado ao GitHub.

O certificado tem validade de um ano e não utiliza carimbo de tempo. A assinatura fica associada ao computador/usuário que gerou a chave. Perder o perfil ou o computador pode exigir novo certificado e nova chave. O script reutiliza o certificado válido correspondente; não aceite troca de chave sem verificar o novo certificado.

O Windows pode continuar indicando fornecedor não confiável (código nativo 0x800B0109). Esse resultado não equivale a uma assinatura de confiança pública. Outros erros de integridade ou assinatura são rejeitados. Não importamos certificados em Root ou Trusted Publishers, nem contornamos alertas. Uma eventual gestão de confiança em máquinas de teste deve ser feita separadamente por TI, conferindo a impressão digital por um canal independente. Não distribuir esta RC a clientes.

O assinador protege o instalador externo somente; não assina os binários internos, nem configura atualizações automáticas. A assinatura interna não substitui uma autoridade certificadora pública, avaliação de segurança do motor, homologação e canal autenticado de atualização.

Referências: [New-SelfSignedCertificate](https://learn.microsoft.com/powershell/module/pki/new-selfsignedcertificate), [Set-AuthenticodeSignature](https://learn.microsoft.com/powershell/module/microsoft.powershell.security/set-authenticodesignature), [opções de assinatura Windows](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options).
