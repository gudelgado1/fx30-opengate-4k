# Sony ILME-FX30 — 4K Open Gate 3:2 (`3840×2560`)

> **Idiomas:** [English](README.md) | **Português (PT-BR)**

Release validado em hardware de **4K Open Gate 3:2 (`3840×2560`)** em tempo de execução para a **Sony ILME-FX30 (Firmware 6.01 / sensor APS-C 6K IMX684 / BIONZ XR)**.

Ativa leitura integral 3:2 do sensor (**`5952×3968` → `3840×2560`**) em **1 sessão USB (~10 segundos)** com zero drops em **XAVC HS 4K** (`23.98p`), **XAVC S 4K** (`23.98p`/`29.97p`) e **XAVC S-I 4K (All-Intra)** (`23.98p`/`29.97p`), além de monitoramento 3:2 correto e caixas de AF/Tracking tanto no LCD da câmera quanto em monitores HDMI externos.

Os estudos paralelos que não fazem parte do patch — header WBI, fingerprint do corpo, identidade do corpo, cópia de `/cp`, diff de dumps, diagnóstico firmware-vs-estado, grid probe — estão indexados em [`studies/`](studies/README.md).

---

## Matriz Validada em Hardware

Testado em **ILME-FX30 (FW 6.01)** com monitor externo **Atomos** (`0` frames dropados em todos os modos):

| Recurso | Status | Detalhes |
|---|---|---|
| **XAVC HS 4K** (`23.98p`) | Validado (0 drops) | `3840×2560` (3:2), HEVC 4:2:2 10-bit, 100M. A FX30 não oferece `25p` nem `29.97p` neste formato |
| **XAVC S 4K** (`23.98p / 25p / 29.97p`) | Validado (0 drops) | `3840×2560` (3:2), H.264 4:2:2 10-bit (100M em `23.98p`, 140M em `25p`/`29.97p`) e 4:2:0 8-bit (100M/60M em `25p`). O `25p` exige o seletor NTSC/PAL em PAL |
| **XAVC S-I 4K All-Intra** (`23.98p / 25p / 29.97p`) | Validado (0 drops) | `3840×2560` (3:2), H.264 4:2:2 10-bit Intra, 240M/250M/300M, divisão dual-core na linha `1280` (emenda invisível), AVC Level `6.0` |
| **XAVC S-I DCI 4K** (`4096×2160`, `24.00p`) | Não suportado | Nunca validado; não funciona com este patch |
| **LCD 4:3 da câmera** | Validado | Letterbox 3:2 real (`640×428` em `(0, 26)`), mantém proporção ao conectar/desconectar HDMI |
| **HDMI Clean** (`HDMI Info. Display = Off`) | Validado | Pillarbox 3:2 exato (`1620×1080` em 1080p, `3240×2160` em 4K) |
| **HDMI Cinema OSD** (`HDMI Info. Display = On`) | Validado | Pillarbox 3:2 exato dentro das barras de info (`1216×810` em 1080p, `2428×1620` em 4K, sem sobrepor texto) |
| **AF & Tracking no HDMI** | Validado | `Spot`, `Center Fix`, `Expand Spot`, `Zone`, `Wide` e Real-time Tracking visíveis e alinhados no monitor externo |
| **Ajuste do pool DMM** (`28.50 MB`) | Validado | Elimina a faixa preta/linha roxa na base do STBY em `XAVC S-I 4K 23.98p` |

> A matriz lista o que foi **gravado**, não o que a tabela cobre: `30/30`, `14/14` e `15/15` são cobertura de tabela `av-cam`/`libmpr`. O `25p` foi gravado em `XAVC S 4K` e `XAVC S-I 4K` com o `NTSC/PAL Selector` em PAL; ele não existe no `XAVC HS 4K` nem no modo NTSC. O `24.00p` existe apenas em `XAVC S-I DCI 4K` (`4096×2160`), nunca foi validado e não funciona com este patch.

Medido com `ffprobe` no cartão (`3840×2560` em todas as linhas):

| clipe | codec | `r_frame_rate` | `pix_fmt` | bitrate do stream |
|---|---|---|---|---|
| `C1401`, `C1402` | XAVC HS 4K | `24000/1001` | `yuv422p10le` | 97, 99 Mbps |
| `C1398`–`C1400` | XAVC S 4K | `24000/1001` | `yuv422p10le` | 97–99 Mbps |
| `C1383`, `C1385`, `C1387`–`C1397` | XAVC S-I 4K | `24000/1001` | `yuv422p10le` | 227–228 Mbps |
| `C1378`, `C1379` | XAVC S 4K | `30000/1001` | `yuv422p10le` | 140 Mbps |
| `C1382`, `C1384`, `C1386` | XAVC S-I 4K | `30000/1001` | `yuv422p10le` | 285 Mbps |
| `C1412` | XAVC S 4K | `25/1` | `yuv422p10le` | 140 Mbps |
| `C1413` | XAVC S 4K | `25/1` | `yuvj420p` | 97 Mbps |
| `C1414` | XAVC S 4K | `25/1` | `yuvj420p` | 57 Mbps |
| `C1415` | XAVC S-I 4K | `25/1` | `yuv422p10le` | 236 Mbps |

`23.98p` mede `24000/1001`, não `24.00`. Não existe clipe `XAVC HS 4K` em `25p`/`29.97p` porque o menu não tem essas linhas.

---

## Compatibilidade e Avisos de Segurança

> **Leia antes de executar na câmera:**
> - **Hardware suportado:** Exclusivamente **Sony ILME-FX30** com **Firmware `6.01`**. Todos os helpers AP e CP validam os bytes esperados antes de escrever e abortam com zero escritas se houver divergência.
> - **Firmware imutável:** Este projeto **nunca** executa atualizador de firmware, grava imagem de firmware ou modifica partições NAND de firmware.
> - **Transparência sobre staging em flash:** O loader USB grava `libJit.so` temporariamente em `/tmp/jiritsu` (VFAT gravável em `/dev/nflasha6`, distinto das partições NAND de firmware) e apaga o arquivo imediatamente após a execução. `/tmp_wbshd` é `tmpfs`. Por isso, qualquer operação live exige a flag explícita `--allow-flash-staging`.
> - **Patches voláteis em RAM:** Tudo roda apenas em memória RAM. Remover a bateria por **~10 segundos** restaura a câmera 100% para stock.
> - **Use por sua conta e risco:** Distribuído no estado em que se encontra, para pesquisa e uso pessoal, sem garantias.

---

## Requisitos e Instalação (macOS)

- **macOS** com Python 3.10+ (testado em Apple Silicon macOS com Python 3.15)
- Cabo USB-C de dados conectado diretamente à FX30
- `ffmpeg` / `ffprobe` (opcional, apenas para auditoria de clipes via `scripts/qa_verify_clip.py`)

Crie o ambiente virtual isolado e instale as dependências:

```zsh
git clone https://github.com/gudelgado1/fx30-opengate-4k.git
cd fx30-opengate-4k

python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

---

## Como Usar

### 1. Verificação de Integridade Offline (sem câmera)
Verifica SHA-256, cabeçalhos ELF64 AArch64, imports de `libsencore.so` e `.init_array` dos 7 binários:

```zsh
.venv/bin/python -I -B run_fx30_opengate.py --verify-offline
```

### 1b. Gate Offline de Composição dos Helpers AP (sem câmera)
Reaplica os quatro helpers AP sobre um probe `av-cam.bin` real e confere ausência de conflitos de guard/site, cobertura completa de `23.98p` (`30/30` registros four-K XAVC HS/S em `2560`), `29.97p` (`14/14`), `XAVC S-I` (`15/15`) e idempotência em reexecução:

```zsh
.venv/bin/python -I -B scripts/verify_ap_composition.py
```

### 2. Aplicar 4K Open Gate Pro (1 sessão USB, ~10 segundos)
Na FX30:
1. Coloque o seletor no modo **Foto (STILLS)**.
2. Deixe **Modo de Conexão USB** em **Armazenamento em Massa (Mass Storage)**.
3. Conecte o cabo USB-C e rode:

```zsh
sudo .venv/bin/python -I -B run_fx30_opengate.py --opengate-pro --allow-flash-staging
```

Ou dê duplo clique em [`RUN_FX30_OPENGATE.command`](RUN_FX30_OPENGATE.command) no Finder e escolha a opção `2`.

Ao concluir:
4. Desconecte o cabo USB-C.
5. Mude o seletor da FX30 para **MOVIE** e grave normalmente em **XAVC HS 4K** (`23.98p`), **XAVC S 4K** ou **XAVC S-I 4K** (`23.98p`/`29.97p`).

---

## Energia, Warmboot (`WBI/LIRO`) e Volta para Stock

Entender o warmboot da Sony (`warm.mode=2`) é essencial em set:

- **Diária contínua:** Mantenha a câmera **ligada** (*Power Save Start Time* em `Off`, alimentada por USB-C PD ou V-Mount). O Open Gate permanece ativo o dia inteiro.
- **Desligar e ligar pela chave ON/OFF (mantendo a bateria):** O **CP zera para stock (`16:9`)**, mas o **AP (`libmpr.so` / `libav.so`) persiste em RAM (`3840×2560`)**. Gravar nesse estado misto gera um arquivo `3840×2560` com tarjas pretas de 200 px em cima e embaixo (16:9 letterbox dentro de 3:2), e o LCD pode exibir uma faixa magenta na base do standby logo após trocar de modo (veja `CONTEXT_FOR_AGENT.md` §5.2).
  - **Para reativar o Open Gate:** Rode `--opengate-pro` novamente (os 4 helpers AP são idempotentes e retornam `NOTHING TO DO` se já aplicados, reaplicando apenas o CP `v7` + `dmmwb`).
  - **Regra prática:** se aparecer uma faixa magenta na base do standby, o estado do CP está desatualizado — rode `--opengate-pro` novamente e não grave nesse estado.
  - **Para voltar 100% para stock (`16:9`):** Desligue a câmera e **remova a bateria por ~10 segundos** para zerar tanto o AP quanto o CP.

### Limpar o snapshot WBI (ferramenta separada, avançado)

O `--opengate-pro` aplica o patch em RAM e **não altera firmware**. Se outra pessoa gravou um `appFw.so` modificado e depois reverteu o arquivo, o boot ainda pode restaurar o snapshot antigo de `/dev/nflasha5` (WBI) e o revert **parecer** que não funcionou. O `scripts/wbi.py` lê, faz backup, limpa e restaura **somente os primeiros 512 B** desse header.

```zsh
# 0) QA read-only: header, tamanho da partição, SHA-256 do appFw.so e backup
sudo .venv/bin/python -I -B scripts/wbi.py qa --allow-flash-staging

# 1) Somente leitura: mostra magic/sections/sector e salva o header no host
sudo .venv/bin/python -I -B scripts/wbi.py hdr --allow-flash-staging

# 2) Limpa (faz backup persistente antes; exige --yes)
sudo .venv/bin/python -I -B scripts/wbi.py clear --allow-flash-staging --yes

# 3) Desfaz antes do cold boot, se necessário
sudo .venv/bin/python -I -B scripts/wbi.py restore logs/wbi_hdr_<...>.bin --allow-flash-staging --yes
```

- O `qa` é o portão: ele retorna **GO** só quando o SHA-256 do `/usr/lib/appFw.so` medido na câmera está em `bins/APPFW_SHA256.txt` **e** o backup da câmera bate com o header atual. Registre um corpo nesse arquivo só depois de confirmar que ele nunca teve o `appFw.so` modificado. Num corpo já limpo ele também retorna **GO**, com "nothing to clear".
- O backup fica no host (`logs/wbi_hdr_*.bin`) **e** na câmera (`/tmp/jiritsu/wbihdr_backup.bin`). Não apague nenhum dos dois até a câmera subir normalmente.
- Depois do `clear`: desligue, **tire a bateria por ≥30 s** e só então ligue. Um restart quente pode continuar usando o snapshot antigo.
- **Risco:** com o WBI limpo, o próximo boot lê o layout de `/usr/lib/appFw.so` do NAND. Se esse arquivo estiver modificado/corrompido, a câmera pode não iniciar. Tenha o caminho de recuperação (USB/oficial) antes.
- A ferramenta **não** é atualizador de firmware e não toca em partições de firmware; o único intervalo de bytes é `nflasha5[0..511]`.
- **Conecte a câmera direto no Mac, sem hub.** A troca para modo serviço faz um reset de dispositivo USB; atrás de hubs em cadeia o primeiro comando pode estourar timeout e a câmera cair do barramento. Se isso acontecer, reconecte o cabo ou desligue/ligue a câmera — nada foi escrito.
- Teste primeiro na sua câmera; não rode `clear` na câmera de outra pessoa sem backup e sem plano de recuperação.
- **Estado do teste:** `hdr` e `hdr --persist` validados em FX30 stock em 2026-11-30 (`WBI2`, `sections=1409`, `sector=512`, bytes 88–511 zero, SHA-256 do dump em `CONTEXT_FOR_AGENT.md` §5.4). `restore --from-camera` validado no mesmo corpo: `write=512`, `fsync=0`, `match=1`. `qa` retornou GO (11/11). `clear` executado no mesmo corpo (`zero=1`, `fsync=0`) e o boot frio, com bateria fora ≥30 s, subiu normalmente com o header ainda todo zero — o bootloader leu o NAND e não regravou o snapshot. O primeiro boot demorou mais que o normal.

Módulos: `bins/fx30_wbi_{hdr,hdrp,qa,clear,restore}_v1.so`; fonte em `sources/fx30_wbi_v1.c`; build com `python3 builders/build_wbi_v1.py`.

Para gerar um pacote pronto para outra pessoa (Python embutido para Apple Silicon e Intel, nada a instalar): `python3 builders/build_dist.py --out dist`.

### Dump cru do NAND pela USB

A câmera não expõe `/dev/nflasha*` como bloco USB, então a leitura tem que rodar dentro dela. O `scripts/nand_dump.py` carrega um payload freestanding próprio e puxa janelas de 1 MiB pelo `GET_FILE2`, com FNV-1a por janela e SHA-256 por partição. Sem a árvore do loader do autor, sem cartão, sem escrita de firmware.

```zsh
# Compilar o payload (zig); o digest vai para bins/FX30_NAND_SHA256.txt
python3 builders/build_nand_v1.py

# O que a câmera reporta (somente leitura)
sudo .venv/bin/python -I -B scripts/nand_dump.py list --allow-flash-staging

# Primeiro portão: 12,5 MB, 12 janelas, 2 lotes
sudo .venv/bin/python -I -B scripts/nand_dump.py dump nflasha4 \
    --out ~/fx30_dump --allow-flash-staging

# O par de sempre
sudo .venv/bin/python -I -B scripts/nand_dump.py dump nflasha4 nflasha23 \
    --out ~/fx30_dump --allow-flash-staging

# Tudo (nflasha6 fica de fora; ela recebe o libJit.so desta sessão)
sudo .venv/bin/python -I -B scripts/nand_dump.py dump-all \
    --out ~/fx30_dump --allow-flash-staging

# Remover resíduos na câmera (partes, manifesto, request, libJit.so)
sudo .venv/bin/python -I -B scripts/nand_dump.py clean --allow-flash-staging

# Teste offline ponta a ponta, sem câmera e sem root
python3 builders/test_nand_dump_sim.py

# Dois zips para entregar: só a ferramenta (~100 KB) ou auto-contido
# para um Mac sem Python e sem pyusb (~41 MB, arm64 + x86_64)
python3 builders/build_nand_dist.py --out dist
python3 builders/build_dist.py --flavor nand --out dist
```

- O device é aberto `O_RDONLY` e lido com `pread`; as escritas em flash são o staging de 13 KB do `libJit.so` e o request de ~64 B, ambos em `nflasha6`.
- As janelas vão para `/tmp_wbshd` (tmpfs). O host confere o FNV antes de gravar `<name>.bin.part`, faz fsync e só então apaga a cópia na câmera. Pull curto é repetido e depois tratado encolhendo a janela (4×) e rebobinando. 1 MiB é o maior tamanho já provado (3.650 janelas, todas inteiras), por isso é o padrão; fronteiras de `.part` continuam válidas se o `--part` mudar depois.
- Uma queda deixa um `.part`; a próxima execução retoma na última fronteira de janela. O manifesto leva o SHA-256 final, o tamanho da janela, a contagem e o digest do payload.
- **Verificado em hardware em 2026-12-03** numa FX30 stock (FW 6.01): o `list` bateu exatamente com o `partitions.txt` (20 devices, 3.827.236.864 B), o `nflasha4` fechou em 1,5 s a 8,4 MB/s e o `dump-all` completou 19/19 partições (3.801.022.464 B, `nflasha6` fora) em 6,3 min, média de 10,1 MB/s, sem pull curto nem retry. As 32 checagens offline continuam rodando sem câmera.
- `nflasha6` recebe o `libJit.so` staged, então a imagem inclui esse artefato transitório. O `dump-all` a omite; `--include-staging` a inclui. O registro detalhado está em [`studies/nand-dump.md`](studies/nand-dump.md).

---

## Diagnóstico e QA de Clipes

```zsh
# Ler estado ativo do CP em modo MOVIE (somente leitura)
sudo .venv/bin/python -I -B run_fx30_opengate.py --probe --allow-flash-staging

# Remover /tmp/jiritsu/libJit.so residual na câmera (se necessário)
sudo .venv/bin/python -I -B run_fx30_opengate.py --clean --allow-flash-staging

# Auditar resolução, fps, drops e emenda dual-core de um clipe gravado
.venv/bin/python -I -B scripts/qa_verify_clip.py /Volumes/<CARTAO>/M4ROOT/CLIP/CXXXX.MP4

# Comparar tabelas AVWN entre dois dumps de probe (confirma persistência 30/30 23.98p e 14/14 29.97p)
.venv/bin/python -I -B scripts/compare_probes.py <probe_base.bin> <probe_live.bin>

# Comparar dois dumps de /cp no host (pasta ou zip; valida stream e SHA256SUMS antes)
.venv/bin/python -I -B scripts/dump_diff.py logs/cp_A logs/cp_B

# Inspecionar o bloco MIS do DGU6 em nor_ldr.img (@0x40000) e comparar com o MIS.bin
.venv/bin/python -I -B scripts/dump_diff.py --mis logs/cp_A
```

Dois corpos FX30 com o mesmo firmware diferem em `/cp` só no `nor_ldr.img`
(133 B de 417.792, parâmetros DGU6 por corpo); `cpapp-b.bin`, `cpImg.dat` e
`MIS.bin` são idênticos. O `MIS.bin` (119.296 B) bate com a região viva em todos
os offsets, exceto 1.129 bytes onde o arquivo de fábrica é `0xff` — os dois
corpos preenchem os mesmos offsets e só 133 valores mudam. O `dump_diff`
decodifica as 23 linhas MIS e o float em `+0x798`. `--self-test` roda sem câmera.

### Bundle de diagnóstico (appFw + WBI + /setting)

O `diag_fx30.py` coleta as três camadas que faltavam para separar firmware,
estado persistido e hardware: o digest do `/usr/lib/appFw.so` (via `fp`), o
header WBI de 512 B (via `hdr`, sem `--persist`) e a árvore `/setting` (via
`cpdump`). A única escrita na câmera é o staging do libJit em `/dev/nflasha6`.

```zsh
# Coletar um corpo (somente leitura; 2 a 4 min)
sudo .venv/bin/python -I -B scripts/diag_fx30.py collect --allow-flash-staging --zip

# Comparar dois corpos, camada por camada (pasta, zip ou dump simples)
python3 -B scripts/diag_fx30.py compare logs/diag_A logs/diag_B

# Self-test offline, sem câmera
python3 -B scripts/diag_fx30.py self-test
```

O bundle tem `diag.json`, `fingerprint.txt`, `wbi_header.bin` e `setting/`.
A comparação mostra appFw igual/diferente (e se está na lista stock), `/cp` +
`/lens` por digest, header WBI (vivo/limpo) e cada arquivo do `/setting` — com
o valor de `sen/smode` quando existe. `psd.bin`, `defdet.bin` e `Backup.bin`
recebem uma nota porque o diagnóstico assume que o updater os
preserva/reescreve; isso não foi reverificado aqui.

O que o bundle não cobre: PMBP (`nflasha23`), EEPROM/OTP, `nflasha4` cru, o
resto de `/usr` além do `appFw.so` e registradores do sensor/AFE.

---

## Estrutura do Repositório

```text
.
├── run_fx30_opengate.py          # Injetor USB de sessão única e verificador offline
├── RUN_FX30_OPENGATE.command     # Launcher interativo de duplo clique para macOS
├── bins/                         # 7 helpers ELF AArch64 validados + SHA256SUMS.txt
├── sources/                      # Código C exato dos 3 helpers CP (v7, dmmwb, probe)
├── builders/                     # Scripts Python reprodutíveis de build (clang + zig)
├── scripts/                      # Gate AP, diff de probe/dumps, QA de clipes, MP4, WBI/cpdump
├── studies/                      # Estudos paralelos: WBI, fingerprint, body ID, cpdump, dump diff, diagnóstico
├── kit/                          # Transporte USB com guarda + Sony-PMCA-RE pinado
├── CONTEXT_FOR_AGENT.md          # Mapa completo de engenharia reversa e handoff técnico
├── AGENTS.md                     # Regras rígidas de segurança para agentes de IA
├── README.md                     # Documentação em Inglês
├── README.pt-BR.md               # Este arquivo (Português)
├── requirements.txt              # Dependências Python do .venv
└── LICENSE                       # Licença MIT + avisos de terceiros
```

---

## Manifesto dos Binários Validados

Todos os hashes conferem com [`bins/SHA256SUMS.txt`](bins/SHA256SUMS.txt):

| Binário | Função | Tamanho | SHA-256 |
|---|---|---:|---|
| `bins/libJit_level19_fx30og_v5.so` | AP: `23.98p` e `25p` XAVC HS/S + `T2` completo + ordem dual-core `A0-unit` | 25.960 B | `f693d89abca68ffae1d64d159d12c1230e23a0413ddb3502621b6786c3316305` |
| `bins/libJit_level19_fx30_30p_v2.so` | AP: `29.97p` XAVC HS/S (composição idempotente com `v5`) | 25.960 B | `4c1f4dbc26257b32c3da5a0178ca2b73707c1db6e912563d0d41aa0221f4e66f` |
| `bins/libJit_level19_fx30_24p_4k_v1.so` | AP: cobre os 18 registros four-K `23.98p`/`25p` XAVC HS/S que o `fx30og_v5` deixava sem patch (12 + 18 = 30/30) | 25.960 B | `64478fdecce32dacba8069489064477eabfcdca9c7903a2c46653ec168f3dfa7` |
| `bins/libJit_level19_fx30_si_2560_v1.so` | AP: `23.98p / 25p / 29.97p` XAVC S-I 4K All-Intra (15 chaves, `r1=1280`, AVC L6.0) | 25.960 B | `959839a1ad645e2073e5444247df64b643453b052d5e2112ca523431ab0fb5e6` |
| `bins/fx30_cp_30p_v7.so` | CP: IMX684 `5952×3968`, `div=2` 29.97p, `3840×2560`, LCD/HDMI 3:2, HDMI AF (15 páginas estáticas, 561 entradas) | 12.896 B | `ce6a593020a4d369b2ae67840e2bbb9575ba9db62c725c243cee757947618dad` |
| `bins/fx30_dmmwb_safe_v2.so` | CP: expansão do pool DMM `0x57f` (`23.53 MB → 28.50 MB`, total `58 MB ≤ 71 MB`) | 4.744 B | `454941d7d03073212d3972b70c7363ed2d0cca484689038cdb5123cd671d0f3b` |
| `bins/fx30_read_probe_v2.so` | CP: probe somente leitura de 1024 B (imager/P2S/outsz/LCD ativos) | 5.832 B | `43c0ec9d8b976b70863859d8c7f4ede0f6324cdd536b66904cad35603d4f1cb7` |

---

## Destaques Técnicos

Para a referência técnica completa de engenharia reversa (endereços, instruções Thumb-2, evidências de validação e por que o `5.7K` foi aposentado), leia [`CONTEXT_FOR_AGENT.md`](CONTEXT_FOR_AGENT.md).

- **Cobertura completa das tabelas 4K entre trocas de codec/fps (`fx30_24p_4k_v1.so`):** Compõe de forma idempotente com `fx30og_v5`, `fx30_30p_v2` e `fx30_si_2560_v1` cobrindo `30/30` registros `23.98p`/`25p` XAVC HS/S (preenchendo os 18 registros gêmeos que `fx30og_v5` deixava sem patch), `14/14` de `29.97p` XAVC S (a FX30 não tem `29.97p` em HS 4K) e `15/15` de `XAVC S-I` — eliminando a regressão de quadro truncado ao alternar entre `XAVC S-I ↔ XAVC S / HS` e `23.98p ↔ 29.97p`.
- **Zero tabelas dinâmicas de RAM no CP:** Todas as 561 entradas de `fx30_cp_30p_v7.so` atuam em 15 páginas estáticas de 4 KB com pre-check rigoroso e readback pós-escrita. Buffers IPC dinâmicos (`0x00fe08a8..0x01171bxx`) e heap RTOS (`0x01903xxx`) nunca são tocados.
- **Patch estático de 42 bytes para Cinema HDMI (`0x001e322a..0x001e3255`):** Dispara exclusivamente quando `display == HDMI` e `OSD sub-rect == 480×360` (`HDMI Info. Display = On`), calculando `out.w = (out.h * 3) >> 1` e `out.x = (disp_W - out.w) >> 1` com margens simétricas dentro das barras de informação.
- **Patches estáticos de 3× 2 bytes para AF/Tracking no HDMI (`0x001284e6`, `0x00128c9c`, `0x00129462`):** Contornam a trava de retângulo 4:3 do LCD quando a saída é HDMI, liberando `cpActAfWindow`, `cpActAfWindowRemoteSend` e `cpActTrackingFrame` com alinhamento automático no retângulo 3:2.

---

## Créditos e Licença
- Nauck.Rec (https://github.com/NauckNauck/NAUCKREC-FX30-UNLOCK-OPENGATE-)
- O transporte de serviço USB usa um subconjunto pinado do [**Sony-PMCA-RE**](https://github.com/ma1co/Sony-PMCA-RE) por `ma1co` (Licença MIT).
- Distribuído sob a [Licença MIT](LICENSE).
