# PRD — cope-warm-up (overlay de counter-strafe e spray ao vivo, para treino offline no CS2)

Data: 2026-12-07 · Status: decisões fechadas (grill), implementação não iniciada · Uso: pessoal

## 1. Contexto

Derivado do **Cope** (`G:\Douglas\Projetos\Cope`), que mostra velocidade, teclas e precisão de cada tiro sobre o replay de uma demo. O cope-warm-up faz a mesma medição **em tempo real**, no jogador local, durante treinos offline, e mostra um **resultado ao fim de cada sessão**.

Regra central (a mesma do Cope): um tiro é **preciso** quando a velocidade horizontal está **abaixo de 34% da velocidade máxima da arma em mão**.

Pedido do usuário além do Cope: medir também **quão fiel é o controle do spray** (ex.: AK-47), para treiná-lo.

## 2. Objetivo

Durante o treino, sem sair do jogo:
- saber, a cada 1º tiro, se foi preciso e **por que** errou (categorias da §3.1);
- ver quanto tempo se perde entre parar e atirar;
- medir a fidelidade do spray dos rifles;
- ao encerrar a sessão, ver um resultado consolidado e guardá-lo para acompanhar a evolução.

## 3. Escopo da v1

### Cenários de treino
- Mapas de mira (aim_botz, prefire) e servidor local vazio (ex.: `map de_mirage`). O usuário atira; não é o foco levar dano.
- Marcador de tag (dano recebido) é **opcional** e não entra no resultado.

### 3.1 Classificação de cada 1º tiro (counter-strafe)

| Categoria | Situação no tiro | Conta como | Cor |
|---|---|---|---|
| Parado | já estava abaixo do limite, sem movimento recente | preciso | cinza |
| Counter-strafe bom | estava andando, parou e atirou abaixo do limite | preciso | verde |
| Cedo | fez o counter-strafe, mas atirou antes de cair abaixo do limite | impreciso | amarelo |
| Andando | atirou ainda segurando a direção, sem tentar parar | impreciso | vermelho |
| Passou do ponto | segurou a tecla oposta demais; a velocidade no tiro aponta contra a direção anterior | impreciso | roxo |

- **Tempo perdido** (só no "bom"): ms entre a velocidade cair abaixo do limite e o tiro.
- **Só o 1º tiro de cada rajada entra no resultado.** Rajada = tiros com menos de ~0,3 s entre si. Os demais aparecem no gráfico.
- Definições iniciais (ajustáveis na fase 2):
  - janela de análise: ~500 ms antes do tiro;
  - "movimento recente": velocidade ≥ limite em algum momento da janela;
  - Parado: sem movimento recente;
  - Bom: movimento recente e velocidade < limite no tiro;
  - com velocidade ≥ limite no tiro:
    - Passou do ponto: velocidade no tiro com sentido oposto (produto escalar < 0) ao do pico de movimento da janela;
    - Andando: as teclas de direção do pico continuam pressionadas no tiro;
    - Cedo: essas teclas foram soltas e/ou a oposta foi apertada antes do tiro.

### 3.2 Armas
- **Counter-strafe:** toda arma de fogo **exceto snipers** (AWP, Scout, autos): rifles, pistolas, SMGs, escopetas, metralhadoras. Limite = 34% de `m_flMaxSpeed` lido da arma no jogo (já considera a mira da AUG/SG). Faca e granadas são ignoradas.
- **Spray:** só rifles: AK-47, M4A4, M4A1-S, Galil AR, FAMAS.

### 3.3 Fidelidade do spray
- Ponto efetivo de cada bala = **ângulos de visão + 2 × aim punch** (`weapon_recoil_scale` padrão = 2).
- Desvio de cada bala = distância angular (graus) entre o ponto efetivo dela e o da 1ª bala do spray. Controle perfeito ⇒ desvio ≈ 0. Já embute o padrão da arma, sem tabela.
- Entram sprays com **≥ 3 balas**.
- ~~Fidelidade % = % das balas com desvio ≤ limite fixo~~ → substituída na fase 3 por **compensação %** = 1 − Σdesvio / Σcoice (balas da 2ª em diante, entre 0 e 100). Coice da bala = 2 × punch vs o da 1ª bala = o desvio que ela teria sem puxar. Sem puxar = 0%, perfeito = 100%, puxar demais também é desvio.
- **Gráfico de desvio médio por número da bala** (1ª…30ª), com o coice médio tracejado, para ver onde o spray quebra.
- Limites conhecidos: o espalhamento aleatório não é medido (de propósito); contra alvo em movimento, acompanhar o alvo conta como desvio. A medida é limpa contra alvo parado.

### 3.4 Sessão e resultado
- **F10** inicia a gravação da sessão; **F10** de novo encerra e mostra o resultado **num painel no próprio overlay** (no lugar do gráfico) até o próximo F10.
- Conteúdo:
  - contagem e % das 5 categorias;
  - tempo perdido médio;
  - compensação % por rifle;
  - gráfico de desvio por bala.

### 3.5 Histórico
- `sessoes.csv`: uma linha por sessão com data, mapa, contagem e % de cada categoria, tempo perdido médio e compensação por arma.
- Um arquivo de **tiros brutos** por sessão: tick, arma, velocidade, teclas, categoria, desvio. Permite recalcular se as regras mudarem.

### 3.6 Overlay durante a sessão
- **Gráfico só do passado:** últimos ~3 s, com o "agora" na borda direita.
- **Teclas, velocidade, barra do limite e `✕ MOVING`:** iguais ao Cope.
- **Tiros no gráfico** coloridos pela categoria (§3.1).
- **Rótulo grande do último 1º tiro** por ~1,5 s (ex.: `CEDO · 34 u/s acima`, `BOM · 45 ms perdidos`). Ao fim de um spray, mostra a compensação dele.
- **Indicador:** `● GRAVANDO · N tiros` ou `F10 para iniciar`.

### Fora (pós-v1)
- Gráfico de evolução dentro do programa (por ora, abrir o CSV no Excel).
- Limite de fidelidade pela distância real até o alvo.
- Snipers.
- Dano recebido no resultado.

## 4. Decisões de arquitetura

| Tema | Decisão | Motivo |
|---|---|---|
| Linguagem | Python 3.11, **venv próprio**, sem `demoparser2`/pandas/pyarrow | Não há demo; dependências mínimas |
| Código | **Cópia própria** do necessário do Cope (anexar + `-insecure`, entity list, `update_offsets.py`, visual). Não importa do Cope | O Cope está fechado e validado; evitar acoplamento. Custo: rodar `update_offsets.py` nos dois após patch |
| Fonte de dados | Memória do `cs2.exe` (pymem, só leitura), **jogador local** | Ao vivo não existe `.dem` |
| Campos (build 14201) | `m_vecAbsVelocity`, `m_pMovementServices→m_nButtons`, `m_iShotsFired`, `m_pWeaponServices→m_hActiveWeapon`, `CCSWeaponBaseVData.m_flMaxSpeed`, `m_bIsScoped`, `m_bIsWalking`, `dwViewAngles`, `m_pAimPunchServices`, `C_CSWeaponBase.m_flRecoilIndex` | Todos presentes no `offsets.json`. **O campo do punch dentro de `m_pAimPunchServices` não foi confirmado** (fase 1) |
| Amostragem | Thread dedicada lendo em alta frequência; uma amostra por tick de jogo (64/s); tiro detectado pela mudança de `m_iShotsFired`/munição | Precisão de 1 tick sem depender do frame rate da UI. A fase 1 confirma qual contador de tick usar ao vivo |
| UI | PySide6 + pyqtgraph, visual do Cope; arrastável sem roubar o foco | Reuso do visual aprovado |
| Atalho | F10 via `GetAsyncKeyState` | Não consome a tecla |
| Versionamento | Sem git | Mesmo padrão do Cope |

## 5. Segurança (requisito obrigatório)

- O CS2 deve rodar com **`-insecure`**; a ferramenta verifica a linha de comando e **recusa anexar** sem a flag. Com `-insecure` o CS2 não entra em servidores VAC, o que garante uso só offline.
- Nenhuma escrita em memória, nenhuma injeção.

## 6. Fluxo do usuário

1. Abrir o CS2 com `-insecure`, em janela sem borda, e carregar um mapa de treino.
2. Rodar o cope-warm-up; o overlay aparece com `F10 para iniciar`.
3. Aquecer à vontade (nada é gravado).
4. F10 inicia a sessão; treinar com retorno a cada tiro.
5. F10 encerra; o resultado aparece no overlay e é gravado em `sessoes.csv` + tiros brutos.
6. F10 de novo volta ao modo ao vivo.

## 7. Fases e critérios de pronto

| Fase | Entrega | Critério de pronto |
|---|---|---|
| 1. Sonda ao vivo | Script de console lendo do jogador local: velocidade, botões, tiros, arma, `m_flMaxSpeed`, ângulos, aim punch, índice do spray, sincronizado ao tick | Platô correndo de AK = 215. `m_flMaxSpeed` da AK/Deagle = 215/230. Pente de 30 balas = 30 tiros detectados. Ponto efetivo de um spray sem compensar desenha o padrão conhecido da AK |
| 2. Classificador + sessão | Console: F10 inicia/encerra, cada 1º tiro impresso com categoria; grava `sessoes.csv` e tiros brutos | ~10 tiros feitos de propósito em cada categoria → ≥ 90% classificados certo. Limites da §3.1 ajustados aqui |
| 3. Spray | Desvio por bala, compensação %, gráfico por bala | Spray na parede sem puxar → compensação baixa; controlando → alta; o gráfico mostra onde quebrou |
| 4. Overlay + resultado | Overlay ao vivo da §3.6 e painel de resultado da §3.4 | Sessão real de ponta a ponta; resultado no overlay bate com o CSV |

## 8. Riscos e pontos a confirmar

- **Campo do aim punch** em `m_pAimPunchServices`: existe, mas o caminho exato não foi testado (fase 1). Sem ele, a fidelidade do spray (§3.3) precisa de outro método.
- **`m_flMaxSpeed` da VData:** se não bater com os valores conhecidos, volta para a tabela fixa do Cope (e as pistolas/SMGs precisariam ser adicionadas a ela).
- **Contador de tick ao vivo:** no replay o Cope usa `serverTickCount`; ao vivo (servidor local), confirmar na fase 1.
- **Regras da §3.1** são ponto de partida; ajustar com uso real.
- **Offsets mudam a cada patch do CS2:** `update_offsets.py` próprio.

### Resultados da fase 1 (2026-12-07, build 14201) — fase concluída
- **Aim punch = `CCSPlayer_AimPunchServices.m_predictableBaseAngle`** (pitch, yaw). Ponto efetivo = ângulos + 2 × isso → desenha o padrão da AK. ~~Lido na amostra anterior ao tiro~~ — **errado, ver fase 3**: o certo é o tick do tiro. `m_unpredictableBaseAngle` fica zerado; `m_vecCsViewPunchAngle` (câmera) é só tremor.
- **`m_flMaxSpeed` da VData confere** (AK 215, Deagle 230). VData = `u64(arma + m_nSubclassID + 8)`; nome em `m_szName`. Tabela fixa não é necessária.
- **Tick:** `serverTickCount` = `clientTickCount` ao vivo; ~0 ticks perdidos com o jogo em foco (sem foco o CS2 cai de fps e pula ticks).
- **Botões:** `u64` em `m_nButtons + 8`. FIRE `0x1`, DUCK `0x4`, W `0x8`, A `0x200`, D `0x400`, WALK `0x10000`. S (`0x10`) e JUMP (`0x2`) não testados.
- **Tiro:** queda do pente e incrementos de `m_iShotsFired` batem (30/30). `m_flRecoilIndex` = nº da bala.
- Velocidade de 840 u/s com W = noclip (bind no Alt, ativado sem querer no Alt+Tab) — o classificador precisa ignorar tiros/amostras em noclip.

### Resultados da fase 2 (2026-12-07)
- **Tiro:** só a queda do pente falha com munição infinita (o `cs2aim_testbed` repõe o pente) → tiro = maior total acumulado entre pente e `m_iShotsFired`, menos o já emitido (evita contar 2× a mesma bala vista em ticks vizinhos).
- **Noclip:** muda `m_nActualMoveType` (2 → 7); `m_MoveType` fica 2. Classifica só com `m_nActualMoveType == 2`.
- **Mira:** `m_flMaxSpeed` é par (normal, com mira); AUG com mira → limite 51 (150 × 0,34). Bit S = `0x10` confirmado.
- **Passou do ponto abaixo do limite = BOM** (decisão do usuário): o tiro é preciso; o atraso aparece nos ms perdidos.
- Quem faz counter-strafe segurando A+D junto (boneco para) praticamente nunca cai em "passou". "Passou" validado só pelos testes (decisão do usuário).
- **CSVs** em `sessoes/`, formato Excel pt-BR: `;` entre colunas, vírgula decimal.
- Fase 2 concluída.

### Fase 3 (2026-12-07) — fase concluída
- `spray.py` (puro) + `test_spray.py`; `leitor.py` lê ângulos e `m_predictableBaseAngle`; `treino.py` imprime cada spray (≥ 3 balas) e a compensação por rifle no resumo; `plota_desvio.py` desenha o desvio médio por bala da sessão.
- Spray = rajada da §3.1 (pausa ≥ 0,3 s) com rifle. Desvio = hypot(Δpitch, Δyaw) com yaw dando a volta em ±180.
- Tiros brutos ganham `spray;bala;desvio` (2 casas); `sessoes.csv` ganha uma coluna por rifle (fixas para os 5).
- Duas balas no mesmo tick recebem o mesmo ponto (raro em rifle a 64 tick).
- **Correção ao vivo:** `m_predictableBaseAngle` é a *base* do punch: o jogo a regrava no tick de cada tiro com o punch real daquele instante (`m_predictableBaseTick` = tick do tiro ou +1, 30/30 na sonda) e entre tiros ela fica **congelada**, sem decair (o decaimento é calculado em código, não gravado). Lendo a amostra anterior ao tiro, a 1ª bala herdava a base do fim do spray anterior (~5°) → bala 2 com 10,6° e fidelidade 0% mesmo puxando. Agora o ponto vem da amostra do próprio tick do tiro; na sonda isso dá o padrão da AK certo (bala 2: 0,2°; bala 9: ~9,5°; depois zigue-zague horizontal).
- Limite fixo testado ao vivo (AK, sem puxar vs puxando: 3%/7% em 0,5°, 7%/66% em 1,5°) e **abandonado**: o coice das primeiras balas da AK é < 1,5° (bala 2: 0,2°; bala 3: ~1,2°), então spray curto sem puxar ganhava balas de graça (5 balas → 50%) e sprays curtos medianos davam 100%. Trocado por **compensação %** (decisão do usuário): na sessão de teste, sem puxar = 0%; sprays curtos que davam 100% caíram para 55–85%.
- **Validação ao vivo (AK, 3 sprays de 30):** sem puxar 0% (desvio = coice bala a bala); puxando bem 81% (desvio máx 3,7° vs coice 11,2°); puxando mal 39% (desvio máx 13,0° na bala 20, acima do coice). Gráfico mostra puxada cedo demais nas balas 2–3 e escape nas 19–20.
- Compensação da sessão/rifle = Σ sobre todas as balas (spray longo pesa mais, porque tem mais coice).
- Tiros brutos ganham `coice`; `sessoes.csv` troca `fid_<rifle>` por `comp_<rifle>`. Se o cabeçalho do `sessoes.csv` existente não bater com o atual, `salvar` dá erro em vez de misturar colunas. Histórico com a métrica antiga: `sessoes/sessoes_antes_compensacao.csv`.
- Aviso no fim do `treino.py` se alguma bala tiver base não regravada no tick do tiro (`m_predictableBaseTick` < tick − 1).

### Fase 4 (2026-12-07) — fase concluída (v1 completa)
- `motor.py`: núcleo sem UI (leitor + classificador + spray + sessão + F10), usado pelo `treino.py` (console) e pelo `overlay.py`.
- `overlay.py` = entrada principal. Thread de leitura roda o motor (1 amostra/tick); a UI Qt desenha um snapshot a cada 15 ms. Visual copiado do Cope (880×330, arrastável sem roubar foco, segue a janela do CS2).
- F10 cicla livre → gravando → resultado → livre. Resultado substitui rótulo e gráfico: % precisos, nº de tiros, duração, tempo perdido, 5 categorias, compensação por rifle e mini-gráfico desvio × coice por bala.
- Rótulo grande ~1,5 s: 1º tiro (categoria + ms perdidos / u/s acima) ou spray que fechou (compensação, pior bala).
- Ctrl+C ou CS2 fechado: salva a sessão aberta e sai. Erro ao gravar aparece em vermelho no overlay.
- Bits JUMP `0x2` e M2 `0x800` confirmados ao vivo.
- Validado ao vivo pelo usuário: trocas A↔D com ms coerentes, JUMP/M2 acendem, F10 volta ao vivo após o resultado, Ctrl+C salva a sessão aberta.
- Resultado no overlay conferido ao vivo contra a linha do `sessoes.csv` (10 tiros, 100% BOM, 103 ms, AK 76%, 0:15): bate.
- **Troca A↔D (pedido do usuário, complementa a §3.1):** regra do strafe-evaluation (github.com/patrikzudel/strafe-evaluation, GPL-3.0; reimplementada, sem copiar código) em `troca.py`. PERFECT = oposta apertada < 1,6 ms após soltar; EARLY = 1,6–200 ms sem tecla; LATE = A+D juntos < 200 ms; acima de 200 ms ignora. Todas as trocas A↔D contam, com ou sem tiro (decisão do usuário). Thread `Teclado` no `motor.py` lê A/D (binds padrão) por `GetAsyncKeyState` a cada ~1 ms — a memória (1×/tick, 15,6 ms) é grossa demais — e só com o CS2 em foco. Ajustes ao original: 1,6 ms exato = EARLY; cada troca avaliada uma vez (sem EARLY falso por soltura velha); solturas antes dos apertos na mesma leitura.
- Saídas: `trocas_<data>.csv` (t_ms desde o início, tipo, ms); `sessoes.csv` ganha trocas, n/pct por tipo, early/late médio (linhas antigas migradas com as colunas novas vazias); overlay mostra a última troca por 3 s e o resumo no painel de resultado; console imprime cada troca.

## 9. Ambiente

- CS2: `D:\SteamLibrary\steamapps\common\Counter-Strike Global Offensive`, 1920×1080, janela sem borda.
- Projeto: `G:\Douglas\Projetos\cope-warm-up\`.
- Python 3.11 disponível (o padrão da máquina é 3.14).
