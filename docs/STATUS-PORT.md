# 📱 Arch Linux nativo no POCO X7 Pro — como está o port?

<p align="center">
  <img src="assets/status-port-20261229/conceito-rodin.jpg" width="100%" alt="Ilustração conceitual de um celular com a identidade visual do Arch Linux." />
</p>

<p align="center"><em>Arte conceitual gerada por IA. Não é uma captura de tela nem uma promessa do visual final.</em></p>

<p align="center">
  <strong>POCO X7 Pro (rodin) · MediaTek Dimensity 8400 / MT6899 · Arch Linux ARM</strong><br>
  Atualização pública de 29 de dezembro de 2026 · 🇧🇷 Desenvolvimento experimental
</p>

> [!IMPORTANT]
> **Já existe Arch Linux nativo rodando em um POCO X7 Pro real. Ainda não é uma alternativa segura ao Android para uso diário.**
> Os testes físicos descritos nesta página usam a base experimental **Linux 6.6.166**. O kernel **7.3.11** deste repositório é outra frente de desenvolvimento, ainda **NAO-FLASHABLE**. Não instale nem grave no seu celular os artefatos experimentais deste repositório.

## 🌱 O que estamos construindo?

O objetivo é transformar o POCO X7 Pro em um celular capaz de rodar um Linux de verdade, com a liberdade do Arch Linux, interface adaptada ao toque, aplicativos Linux e acesso ao hardware do aparelho.

Não estamos falando de um terminal instalado dentro do Android ou de uma máquina virtual. Na bancada de testes, o Arch inicia diretamente no celular com seu próprio kernel, sistema de arquivos e interface gráfica. Isso já é um marco importante, mas ligar a tela e abrir aplicativos não é o mesmo que ter um telefone completo.

O trabalho agora é fazer cada parte funcionar de forma confiável, principalmente **bateria, temperatura e repouso do processador**, antes de aumentar a frequência da tela ou oferecer uma versão para outras pessoas.

## 📊 Quanto falta?

Temos três números diferentes. Eles não podem ser somados nem confundidos.

| Frente | Progresso comprovado | O que esse número significa |
|---|---:|---|
| 🐧 Port nativo — Wave 2 / checklist atual | **35/58 · 60,3%** | Objetivos validados até esta atualização, incluindo interface, hardware e documentação. Ainda há 23 pendências. |
| 🧪 Kernel 7.3.11 — auditoria offline | **162/190 · 85,26%** | Resultado auditado no commit `04c4667`, conforme o [README](../README.md). Compilar, testar em bancada ou QEMU não equivale a funcionar no celular. |
| 📱 Kernel 7.3.11 — validação física | **0/190 · 0%** | O 7.3 ainda não possui validação física no aparelho segundo a matriz deste repositório. |

```text
Port .166 · checklist Wave 2  ████████████░░░░░░░░  60,3%
Kernel 7.3 · auditoria offline █████████████████░░░  85,26%*
Kernel 7.3 · hardware         ░░░░░░░░░░░░░░░░░░░░   0%
```

* Placar de auditoria do SHA `04c4667`; não transfere automaticamente para outros commits. O placar **60,3% não significa que 60,3% de todo o hardware do telefone esteja funcional**, nem permite calcular uma data de lançamento. É a régua de 58 objetivos da etapa em andamento, não uma porcentagem oficial de prontidão para uso diário.

### Os 23 objetivos que ainda faltam nessa etapa

| Área | Objetivos pendentes |
|---|---:|
| 🖐️ Interface, dock, teclado, gestos e janelas | 11 |
| 🔋 Energia, proteção térmica e frequências de tela | 4 |
| 🎨 GPU, apresentação gráfica e telemetria | 4 |
| 📦 Aplicativos e reprodução de vídeo | 3 |
| 👆 Compatibilidade com FocalTech | 1 |
| **Total** | **23** |

Muitas dessas pendências já têm correções preparadas em código ou testes de bancada. Elas só entram na contagem de concluídas quando a evidência exigida é obtida.

## 📸 Imagens reais do aparelho

<table>
<tr>
<td align="center" width="50%"><img src="assets/status-port-20261229/rodin-real-20261226.png" width="295" alt="Captura real do Arch Linux 6.6.166 com o dock exposto, em 26/12/2026." /><br><strong>26/12 — desktop e dock</strong></td>
<td align="center" width="50%"><img src="assets/status-port-20261229/rodin-real-20261229.png" width="295" alt="Captura real do Arch Linux 6.6.166, barra de status e papel de parede, em 29/12/2026." /><br><strong>29/12 — tela real da bancada</strong></td>
</tr>
</table>

São capturas do próprio POCO X7 Pro rodando **Linux 6.6.166**, não renderizações e não imagens do kernel 7.3. O texto “≈60%” faz parte do papel de parede de acompanhamento; o placar documentado é o da tabela acima. As imagens registram momentos específicos, não certificam todos os componentes.

## ✅ O que já funciona no aparelho de testes?

| Funcionalidade | Estado atual | Na prática |
|---|---|---|
| Inicializar o Arch Linux nativo | ✅ Funciona | O sistema inicia no aparelho real com kernel 6.6.166 e serviços Linux. |
| Sistema de arquivos do Arch | ✅ Funciona na bancada | O rootfs pode ser montado com leitura/escrita e persistência. Isso não valida redimensionamento das partições do Android. |
| Tela sensível ao toque Goodix | ✅ Funciona na unidade testada | Toques reais, aplicativos, gestos e interface responderam. Outros módulos de painel ainda precisam ser identificados e testados. |
| Tela física e brilho | ✅ Básico funcional | Imagem e controle de brilho; modo de 60 Hz comprovado na bancada. |
| Wi-Fi e SSH | ✅ Funciona | Foi possível conectar à rede e administrar o Arch remotamente. |
| Conexão USB para desenvolvimento | ✅ Funciona | Canal de acesso ao sistema pelo computador, usado para depuração e coleta. Não equivale a validar todos os modos USB. |
| Botão Power e despertar | ✅ Testado | Despertar com um único toque foi confirmado após boot. |
| Capturas de tela e bloqueio | ✅ Básico testado | O print foi confirmado com a sessão desbloqueada e bloqueado durante a tela protegida. O desbloqueio pelo teclado nativo também foi observado. |
| Desktop Linux e barra de status | ✅ Funciona na bancada | Umbriel e Noctalia executam a interface no painel físico. |
| Abrir e fechar aplicativos | ✅ Básico testado | Janelas Linux foram abertas, e o fechamento individual pelo dock preservou a outra janela que estava aberta. |

“✅ Funciona” se refere à função e ao teste descritos, em **uma unidade de desenvolvimento**. Não é uma certificação de estabilidade em qualquer configuração.

## 🟡 O que funciona parcialmente?

| Funcionalidade | Estado | O que ainda falta |
|---|---|---|
| Dock e navegação por toque | 🟡 Em refinamento | Deslize, recolhimento e menu de toque longo funcionam em cenários testados; overflow, fechamento em grupo e integração completa com teclado ainda precisam de validação. |
| Teclado virtual PT-BR | 🟡 Em refinamento | Digitação, layout e abertura foram exercitados. Falta concluir todos os gestos, ajustes de redimensionamento, ditado e experiência da tela de bloqueio. |
| Organizar várias janelas (tiling) | 🟡 Parcial | Duas janelas empilhadas puderam ser redimensionadas pelo dedo. Layout em T, quatro janelas, transferência entre áreas e alça de toque ainda têm testes físicos pendentes. |
| Aplicativos Linux | 🟡 Parcial | Telegram, OpenCode Dev, navegador e outros clientes Wayland puderam abrir. Isso não garante cada função de cada aplicativo; há travamentos e questões gráficas em investigação. |
| GPU Mali e aceleração gráfica | 🟡 Parcial | Há progresso nos drivers, interfaces e renderização. Ainda falta provar aceleração estável, utilização/frequência reais, vídeo e comportamento sustentado. |
| Bluetooth | 🟡 Detectado | O controlador foi enumerado; pareamento, áudio e estabilidade não estão comprovados de ponta a ponta. |
| NFC | 🟡 Detectado | A presença do driver não prova leitura/escrita de tags ou pagamentos. |
| Bateria e carregamento | 🟡 Leituras disponíveis | Existem leituras de tensão, corrente, temperatura e porcentagem. Os estados de carga e a interpretação/atualização das medições ainda têm inconsistências. |
| Sensores | 🟡 Parcial | Há sensores térmicos e ADCs detectados. Acelerômetro, giroscópio, calibração e outras funções ainda exigem integração. |
| Áudio | 🟡 Estrutura em investigação | Enumerar dispositivos de áudio e drivers não prova alto-falante, microfone ou reprodução segura. |
| Outras interfaces móveis | 🟡 Bancada | Phosh/Phoc têm provas em ambiente ARM64 emulado; GNOME Mobile, Plasma Mobile e alternativas estão em estudo. Isso não garante uma sessão utilizável no painel real. |

### 🎯 Recursos da interface em desenvolvimento

A proposta é que o celular tenha um desktop Linux que faça sentido **sem teclado ou mouse físico**: dock inteligente, teclado na tela, janelas arrastáveis, divisões de tela, controle de energia e tela de bloqueio coerentes.

As alterações mais recentes foram preparadas para tornar a alça de redimensionamento discreta e específica ao toque e mostrar o dock no início da sessão por cerca de 30 segundos. A primeira troca da interface foi revertida ao detectar uma condição inesperada do teclado. Uma nova implantação supervisionada foi concluída na mesma madrugada, sem reiniciar o kernel. As duas alterações estão instaladas, mas **a aceitação do gesto e do comportamento após iniciar a sessão ainda não foi confirmada fisicamente**. Por isso não aumentam o placar.

## 🔴 O que ainda impede o uso diário?

| Área | Situação |
|---|---|
| 🔋 Autonomia e repouso profundo do processador | **Prioridade máxima.** O primeiro teste físico de recuperação do repouso profundo nos três grupos de núcleos passou (veja abaixo). Um reinício experimental também passou; falta habilitação permanente, proteção térmica e autonomia real. |
| 🌡️ Proteção térmica confiável | Ainda precisamos comprovar o controle de calor e a resposta de proteção, não apenas mostrar temperaturas na tela. |
| 📶 Telefonia e dados móveis | Chamadas, SMS e dados via SIM não estão validados como funcionais de ponta a ponta. |
| 📷 Câmeras | A integração dos sensores e do processador de imagem continua pendente; ainda não há uma câmera funcional comprovada. |
| 🎧 Reprodução, alto-falante e microfone | Caminhos de áudio e segurança dos amplificadores ainda exigem validação física. |
| 🧭 GPS, impressão digital e sensores de movimento | Não funcionam de forma comprovada para uso diário. |
| 🎬 Decodificação de vídeo, jogos e aceleração sustentada | Ainda precisamos validar qualidade, estabilidade, desempenho e consumo real. |
| 📱 90 Hz · 120 Hz | Mantemos 60 Hz como modo comprovado; taxas maiores ainda dependem dos controles de energia e térmicos. |
| 📦 Instalador e atualização pública | Não há instalador ou pacote recomendado para usuários. Partições e recuperação do Android devem ser preservadas. |

## 🔋 Prioridade atual: deixar o celular frio em repouso

<p align="center">
  <img src="assets/status-port-20261229/conceito-energia.jpg" width="100%" alt="Ilustração conceitual de um processador móvel com regiões luminosas e inativas." />
</p>
<p align="center"><em>Arte conceitual gerada por IA; não representa a medição elétrica ou térmica do chip real.</em></p>

Um celular precisa conseguir consumir muito pouco quando não está fazendo nada. No Arch atual, “0% de CPU” na interface **não significa** que o hardware entrou no repouso mais econômico.

Em uma coleta passiva na unidade de bancada, com o sistema praticamente ocioso, o firmware devolveu **366 de 366 recusas de estados mais profundos**. Uma coleta curta posterior confirmou que o núcleo grande ficou quase todo o tempo em repouso superficial, com **85 novas recusas** em cerca de 1,5 segundo. Os demais núcleos também são afetados.

O resultado é uma condição que pode contribuir para calor e menor autonomia até quando a tela está apagada. Em um momento, os sensores reportaram aproximadamente **65 °C no SoC e 42 °C na bateria**, com menos de 1% de uso de CPU. São leituras do aparelho, não uma medição independente ou uma previsão de duração da bateria.

### 🟢 Atualização da madrugada — primeiro repouso profundo comprovado!

Encontramos uma dependência de gerenciamento de energia que faltava no Arch e testamos uma correção experimental, sem trocar o kernel e sem reiniciar o aparelho. Em duas janelas naturais de aproximadamente cinco segundos no mesmo boot, o resultado mudou:

| Grupo de núcleos | Entradas profundas antes | Entradas profundas depois |
|---|---:|---:|
| Pequenos (4) | 0 | 924 |
| Médios (3) | 0 | 585 |
| Grande (1) | 0 | 438 |
| **Total** | **0** | **1.947** |

As rejeições caíram de **1.110 para 84 (92,4% a menos)**. O núcleo grande permaneceu aproximadamente 3,96 dos cinco segundos em repouso profundo. O sistema continuou acessível.

> [!NOTE]
> **Após cinco minutos**, a residência profunda manteve-se em 88,6% nos núcleos pequenos, 93,5% nos médios e 82,1% no núcleo grande, na janela de repouso observada. A bateria estava a 36,6 °C. Não estamos prometendo 92,4% de economia de bateria; essa porcentagem se refere somente às rejeições de idle.

**Reinício de validação:** o mesmo kernel 6.6.166 voltou normalmente ao Arch, carregou o módulo de teste automaticamente uma única vez, e os contadores dos três grupos voltaram a registrar repouso profundo. Nenhum serviço falhou. A habilitação diária ainda não está ativa; faltam estabilidade prolongada, proteção térmica e medição comparável de autonomia. O resultado não é uma validação física do kernel 7.3.

Seguimos com energia como prioridade: consolidar o caminho de inicialização, comprovar a proteção térmica e medir o consumo em condições equivalentes. Reduzir apenas a carga gráfica ou limitar o processador não é o objetivo final.

## 🧭 Próximos marcos

1. **Consolidar a energia e o idle:** consolidar a ativação diária após o teste de reinício aprovado, melhorar as medições e demonstrar proteção térmica e autonomia reais.
2. **Consolidar a experiência móvel:** teclado, dock, janelas em T/quad, gestos e tela de bloqueio.
3. **Completar os subsistemas de hardware:** áudio, telefonia, sensores, GPU, câmeras e carregamento, com testes seguros.
4. **Avançar no kernel 7.3.11:** portar e verificar cada subsistema de maneira independente, sem herdar mecanicamente as provas do kernel .166.
5. **Preparar uma versão de teste responsável:** imagens reproduzíveis, instruções claras, segurança de instalação e recuperação, somente depois dos requisitos necessários.

Não há data prometida para uma ROM de uso diário. A prioridade é que o port seja **realmente utilizável e recuperável**, e não que apenas pareça pronto em um vídeo.

## 💙 Acompanhe o projeto

- [Página inicial do kernel 7.3](../README.md) — estado técnico e aviso de segurança.
- [Roadmap técnico](roadmap.md) — objetivos de desenvolvimento.
- [Como interpretamos a validação](GATES-E-PLACAR.md) — diferença entre código, bancada e hardware.
- [Issues públicas do kernel 7.3](https://github.com/Deivisan/rodin-arch-kernel-7.3/issues) — acompanhe os problemas desta frente.
- [Repositório público do kernel LTS 6.6](https://github.com/Deivisan/rodin-arch-kernel-6.6) — linha de desenvolvimento usada no bring-up nativo.

Contribuições, relatos e pesquisa são bem-vindos. **Não flasheie os artefatos do 7.3**. Fotos ou prints do port podem mostrar o estado da bancada, mas não substituem uma prova de funcionamento na sua unidade.

---

<p align="center"><strong>Um telefone Linux de verdade, um subsistema por vez.</strong><br>Projeto experimental independente · desenvolvido por Deivison Santana.</p>
