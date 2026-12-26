# w9-73-binder9 — binder/binderfs: necessidade real vs HAL ausente (kernel 7.3 rodin)

**NAO-FLASHABLE, HW=0, `authorizes=false`.** Eixo novo (nenhuma lane binder
anterior em `docs/swarm/`). Esta lane não grava, flasheia, reboota nem toca
UFS/GPT/partição, e não faz push. Teto do checker:
`bloqueado-sem-userspace-android-nao-flashable`.

## A pergunta

O kernel mainline traz `CONFIG_ANDROID_BINDER_IPC` e binderfs. Isso serve
para alguma coisa num Arch Linux ARM puro no rodin (MT6899)? **Não, hoje.**
Binder é só o transporte IPC do kernel Android. Quem dá sentido a ele é o
userspace que não existe no Arch:

| Contexto | Dispositivo | Context manager | Estado aqui |
|---|---|---|---|
| binder | `/dev/binder` | servicemanager | ausente — sem framework Android, ninguém registra/descobre serviço |
| hwbinder | `/dev/hwbinder` | hwservicemanager | ausente — HALs HIDL vendor não rodam sem a pilha Android |
| vndbinder | `/dev/vndbinder` | vndservicemanager | ausente — serviços vendor AIDL idem |

Cada dispositivo binderfs é um contexto isolado com seu próprio context
manager; montar binderfs ou ligar o símbolo **não cria serviço nenhum**.
Nunca alegar serviço vivo: `servicos_vivos=[]`, `manager_presente=false` e
`servico_vivo=false` nos três contextos, tudo `medido=false`.

## Cenários

- **arch-puro** (o real): IPC é dbus/sockets do systemd. Binder ligado só
  ampliaria superfície de ataque do kernel sem consumidor. Proposta:
  `CONFIG_ANDROID_BINDER_IPC/BINDERFS` desligados, selftest desligado,
  `BINDER_DEVICES` no padrão apenas se um dia for ativado. Estado de todos:
  `nao-medido` (desenho, não leitura de defconfig nem de hardware).
- **waydroid-futuro**: único cenário com necessidade plausível — container
  Android pede binderfs em `/dev/binderfs` + servicemanager próprio da
  imagem + ashmem/memfd. Não instalado, não decidido, não medido:
  `presente=false`. Se um dia for decisão do Deivison, reabre-se a lane com
  medição real; até lá, condicional não vira necessidade.
- **hal-vendor-reaproveitada**: atalho inviável. HAL ausente não nasce de
  símbolo de kernel — exigiria hwservicemanager, SELinux Android, blobs e
  bibliotecas vendor. Subsistema do rodin se resolve com driver mainline,
  não ressuscitando a pilha HAL.

## Uso

```sh
python3 lab/swarm/w9-73-binder9/binder9_gen.py      # regenera matriz+fixtures
python3 lab/swarm/w9-73-binder9/binder9_checker.py  # exit 0 = teto bloqueado ok
python3 -m unittest tests.test_swarm_w9_73_binder9 -v
```

Fixtures `fail-*.json` (≥12) cobrem autorização contrabandeada
(`true`/`"false"`/0/bool-como-int), serviço/manager promovidos, contexto
faltando/trocado, necessidade promovida/inventada, config medida ou ligada,
cenário presente, contrabando acentuado (NFKD) e campo extra.

## Limites honestos

- Nada foi lido de defconfig real, `/dev` ou hardware: símbolos e contextos
  são o desenho mainline conhecido, marcados `nao-medido`.
- A proposta "desligado no Arch puro" é recomendação desta lane, não
  aplicada a nenhum defconfig (`aplicado=false`, `acoes_agora=[]`).
