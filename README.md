# 🚀 Space RAM

Jogo de nave em estilo arcade 2D. Os bosses roubaram todos os cupons de RAM barata. Derrote os 3 bosses, recupere os cupons e finalmente dê o upgrade no seu PC!

Feito em **Python + Pygame** para computador, com uma versão **web (HTML5)** que roda e instala no celular.

## ✨ Recursos

- **15 rodadas** com um boss nas rodadas **5, 10 e 15**, e depois o **modo infinito** com bosses cada vez mais fortes.
- **5 tipos de inimigos:** nave, memória RAM, placa de vídeo, processador e placa-mãe.
- **3 bosses** que atacam com as memórias RAM roubadas: chuva de RAM, varredura pela tela, leques de tiros e reforços.
- **Loja de upgrades:** vida e dano infinitos, além do míssil teleguiado (só causa dano em bosses).
- **8 naves**, cada uma com vida, dano, velocidade e cadência próprias, liberadas por bosses e desafios.
- **Loja de naves (ESCOLHER NAVE)** no menu e na pausa, com **missões individuais por nave**: cada nave tem o seu próprio progresso de inimigos e bosses, e quem cumpre a missão ganha a **skin** daquela nave. A troca de nave na pausa não reinicia a fase nem perde pontos.
- **Jogo salvo:** continue de onde parou (rodada, pontos e upgrades), podendo trocar de nave.
- **Tela de carregamento**, pergunta do **nome do jogador**, **música** e efeitos sonoros com **volume ajustável** nas configurações.
- Itens que caem dos inimigos: vida e bônus de dano.

## 🎮 Como jogar

| Ação | Computador | Celular |
|---|---|---|
| Mover | `WASD` ou setas | arrastar o dedo na tela |
| Atirar | botão esquerdo do mouse | automático |
| Míssil (só em bosses) | `Espaço` | botão **MÍSSIL** |
| Loja de upgrades | botão **LOJA**, tecla `L` ou pausa | botão **LOJA** |
| Pausa | `ESC` ou `P` | botão **Pausa** |

## 🖥️ Rodando a versão de computador (Python)

Requisitos: Python 3 e **pygame 2** ou mais novo.

```bash
pip install pygame
python main.py
```

A pasta `assets/` precisa ficar ao lado do `main.py`. O progresso é salvo no arquivo `save.json`.

## 📱 Versão web e app instalável

A versão web é um único arquivo HTML (canvas), com controle por toque, sem precisar instalar nada. Hospedada em um site com HTTPS, ela também pode ser instalada como app no celular (PWA), com ícone e tela cheia, e funciona sem internet.

## 🗂️ Estrutura

```
space_ram/
├── main.py          # o jogo inteiro (Pygame)
├── assets/          # imagens, skins, sons, música e fonte
└── save.json        # criado ao jogar (progresso)
```

## 🎨 Créditos

- Sprites de naves, inimigos, lasers, itens, fundos, efeitos, sons e fonte: **[Kenney](https://kenney.nl)**, pacote *Space Shooter (Remastered)* (domínio público, CC0).
- Memórias RAM (ataque dos bosses) e botão amarelo: arte do autor do jogo.
- Skins dos bosses e das naves, placa de vídeo, processador e placa-mãe, ícone, capa e música em estilo chiptune: criados com a ajuda do **Claude (Anthropic)**.

## 📄 Licença

Defina a licença do seu código aqui (sugestão: MIT). Os assets da Kenney são CC0.
