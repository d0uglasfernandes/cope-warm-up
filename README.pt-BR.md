# cope-warm-up

[English](README.md) · **Português (BR)** · [Español](README.es.md)

Overlay **ao vivo** de counter-strafe e spray para treino offline no CS2 (aim_botz, prefire, servidor local).

- Classifica o 1º tiro de cada rajada: **Parado / Counter-strafe bom / Cedo / Andando / Passou do ponto**. Nos counter-strafes bons, mostra o tempo perdido em ms.
- Avalia cada troca A↔D (PERFECT / EARLY / LATE).
- Mede a compensação do spray nos rifles (AK, M4A4, M4A1-S, Galil, FAMAS).
- F10 abre e fecha uma sessão. No fim aparece o resultado no próprio overlay, e a sessão é salva em `sessoes\`.

Só Windows. Só offline.

## Requisitos

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). Na instalação, marque "Add python.exe to PATH".
- CS2 instalado

## Instalação (uma vez)

No `cmd.exe`, dentro da pasta do projeto:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Configurar o CS2

Na Steam: CS2 → Propriedades → Opções de inicialização:

```
-insecure
```

- `-insecure` é **obrigatório**. A ferramenta lê a memória do jogo e se recusa a rodar sem essa opção.
  **Com `-insecure` você não entra em servidores com VAC.** Tire a opção antes de jogar online.
- Modo de vídeo: **"Tela cheia em janela"** ou janela. Em tela cheia exclusiva o overlay não aparece.

## Uso

1. Abra o CS2 e entre num mapa offline (por exemplo, aim_botz ou um servidor local).
2. No `cmd.exe`, na pasta do projeto:
   ```
   .venv\Scripts\python overlay.py
   ```

Atalhos:

| Tecla | Ação |
|---|---|
| F10 | inicia a sessão → encerra e mostra o resultado → volta ao ao vivo |
| Alt + roda do mouse (sobre o overlay) | aumenta/diminui o overlay |
| Arrastar | move o overlay |
| Ctrl+C (no console) | sai, salvando a sessão aberta |

Cores dos tiros no gráfico: verde = bom, cinza = parado, amarelo = cedo, vermelho = andando, roxo = passou do ponto.

## Idioma

Inglês por padrão; também português (BR) e espanhol. Escolha com `--lang en|pt|es`
(ex.: `.venv\Scripts\python overlay.py --lang pt`, vale também para `treino.py`). A escolha fica salva em
`cope_warm_up_config.json` e é usada nas próximas execuções sem precisar repetir. Os CSVs de sessão não mudam
(colunas e categorias continuam iguais, para o histórico seguir comparável).

## Resultados

Ficam na pasta `sessoes\` (CSV com `;` e vírgula decimal, abre direto no Excel):

- `sessoes.csv`: uma linha por sessão
- `tiros_*.csv` e `trocas_*.csv`: dados brutos de cada sessão

Feche o `sessoes.csv` no Excel antes de encerrar uma sessão. Com o arquivo aberto, a gravação falha.

## Depois de um patch do CS2

Se a ferramenta parar de ler dados (valores zerados ou erros), os offsets de memória mudaram. Atualize com:

```
.venv\Scripts\python update_offsets.py
```

Ele baixa os offsets do projeto público [cs2-dumper](https://github.com/a2x/cs2-dumper) para `offsets.json`.

## Outros scripts

- `treino.py`: o mesmo treino, só no console (sem overlay)
- `plota_desvio.py`: gráfico do desvio por bala do spray
- Testes: `.venv\Scripts\python -m unittest`
