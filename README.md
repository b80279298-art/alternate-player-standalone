# Alternate Player — Twitch & Kick (standalone)

Um único `index.html` para assistir streams da **Twitch** e da **Kick**, sem
extensão de navegador: basta abrir a página, colar o link do canal (ou só o
nome dele) e clicar em **Assistir**. O botão **casinha** na barra superior
volta à tela inicial.

É uma versão autônoma (HTML único) do player da extensão
**Alternate Player for Twitch.tv**, com as mesmas estética, controles,
estatísticas, configurações e temas do original — mais o suporte à Kick.

## Como usar

1. Baixe o `index.html` (ou use a página publicada via GitHub Pages).
2. Sirva-o via HTTP — por exemplo `python3 -m http.server` na pasta — ou
   hospede em qualquer host estático. Abrir direto como `file://` também
   funciona na maioria dos casos, mas as regras de CORS de alguns
   navegadores podem bloquear o vídeo; o servidor local é o recomendado.
3. Na tela inicial, escolha **📺 Twitch** ou **🎬 Kick** (colar um link
   `twitch.tv/...` ou `kick.com/...` seleciona a plataforma sozinho), cole
   o link do canal e clique em **Assistir**.
4. Abra o chat pelo ícone na barra superior. Dá para arrastar o divisor
   entre vídeo e chat; a fonte do chat acompanha a largura escolhida.

## Chat

O chat embutido (iframe) do Twitch é bloqueado quando a página não está em
um domínio `@twitch.tv` (`X-Frame-Options`/CSP), então o painel usa um chat
próprio, somente leitura, com o mesmo visual escuro (fundo preto AMOLED):

- **Twitch:** IRC anônimo (`justinfan`) via WebSocket.
- **Kick:** canal `chatrooms.{id}.v2` via Pusher, com pré-carga do histórico
  e polling de reserva.

Sem login da Twitch/Kick não é possível enviar mensagens — para escrever,
use o site oficial.

## Favoritos, avisos ao vivo e Smart TV

- **Favoritos:** botão ⭐ na barra superior do player para favoritar o canal
  atual (Twitch ou Kick). A lista fica na tela inicial, salva localmente, com
  botão de remover (×) em cada item.
- **Ao vivo:** a cada 30s o app verifica os favoritos; quem estiver ao vivo
  ganha o selo **● AO VIVO · espectadores** e, ao entrar ao vivo, um **banner**
  clicável aparece (na tela inicial e sobre o player).
- **Controle remoto (Smart TV / D-pad):** setas movem o foco entre botões e
  campos (com contorno visível), **Enter** ativa, setas em cima/baixo rolam o
  chat quando ele está focado, e **Voltar/Escape** retorna à tela inicial.

## Limitações conhecidas

- Modo anônimo: seguir canal, clips e enviar mensagens de chat não funcionam
  (exigem cookies/conta das plataformas, inacessíveis a partir de uma página).
- As playlists mestre/variantes da Twitch e da Kick só são entregues aos
  domínios oficiais; por isso passam por proxies CORS públicos com cadeia de
  alternativas (os segmentos de vídeo vão direto). Se um proxy cair, recarregue
  a página. Dá para usar o seu próprio proxy com `?proxy=<prefixo>` ou
  `localStorage["tw5-proxy"]` (`?proxy=off` desliga).
- O envio de relatório/feedback ao autor original pode falhar (servidor
  antigo da extensão).

## Reconstruindo a partir do código-fonte

Requer Python 3. Em `extension-src/` está o código da extensão original;
`build.py` gera o `index.html` único (embute CSS/JS/worker/SVGs, substitui as
APIs de extensão por equivalentes web e adiciona os caminhos da Kick):

```bash
python3 build.py
```

## APK (Android)

O APK é gerado pelo **GitHub Actions** (workflow "Build APK"): usa Capacitor
para empacotar o `index.html` em um WebView Android
(`com.b80279298.alternateplayer`, SDK 35, API mínima 23).

- **Baixar:** baixe o artefato `alternate-player-apk` na aba **Actions** da
  execução mais recente, ou pegue o APK anexado às **Releases** (tags `v*`).
- **Gerar uma release:** crie e envie uma tag — `git tag v1.0.0 && git push origin v1.0.0`.
- **Localmente:** `npm ci && cp index.html www/index.html && npx cap sync android && cd android && ./gradlew assembleDebug`
  (requer JDK 17 e o Android SDK; o APK sai em `android/app/build/outputs/apk/debug/app-debug.apk`).

## Créditos e licença

Player original: **Alternate Player for Twitch.tv**, de
**Alexander Choporov (CoolCmd)** — BSD 3-Clause (veja `LICENSE`).
Esta versão autônoma mantém os créditos e a licença; as adaptações
(shim de APIs, tela inicial com seletor Twitch/Kick, chat próprio e suporte
à Kick) estão marcadas no código como `tw5`/`kick`.
