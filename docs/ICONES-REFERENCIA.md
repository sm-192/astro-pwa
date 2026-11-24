# Ícones Astroberry

Traço 1.75, viewBox 24×24, cor via `currentColor`. Clique em um ícone para copiar o SVG.

## Como usar

```
<!-- 1. cole o sprite uma vez no index.html -->
<!-- 2. use em qualquer lugar: -->
<svg class="icon"><use href="#i-camera"/></svg>

.icon{width:28px;height:28px;fill:none;stroke:currentColor;
  stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
```

## Variações

- `i-histograma`: eixos X/Y com linha serrilhada (estilo do print).
- `i-histograma-barras`: versão alternativa em barras.
## Alterando a cor

Todos os ícones usam `currentColor`, então seguem a propriedade `color` do CSS:

```css
.icon { color: #8a948c; }          /* inativo (cinza) */
.icon.ativo { color: #2ee06f; }    /* ativo (verde) */
.btn:hover .icon { color: #fff; }  /* ao passar o mouse */
```

Também funciona herdando do elemento pai:

```html
<button class="btn" style="color:#2ee06f">
  <svg class="icon"><use href="#i-camera"/></svg>
</button>
```

Para mudar a espessura do traço, ajuste `stroke-width` no `.icon` (`1.5` mais fino, `2` mais grosso).

## Obturador com efeito de carregamento

O símbolo `i-obturador` do sprite é a versão estática. Para animar o progresso da captura, use o SVG **inline** abaixo: dentro do sprite, o CSS externo não alcança as partes internas do ícone.

```html
<svg class="obturador" viewBox="0 0 60 60" aria-hidden="true"><circle class="trilho" cx="30" cy="30" r="27" pathLength="100"/><circle class="progresso" cx="30" cy="30" r="27" pathLength="100"/><circle class="miolo" cx="30" cy="30" r="22"/></svg>
```

```css
.obturador { width: 56px; height: 56px; color: #fff; }
.obturador .trilho { stroke: #3a423c; }
.obturador .miolo { fill: currentColor; stroke: none; transform-origin: center; transition: transform .2s; }

.obturador .progresso {
  stroke: #2ee06f;
  stroke-dasharray: 100;
  stroke-dashoffset: 100;           /* anel vazio */
  transform: rotate(-90deg);        /* começa no topo */
  transform-origin: center;
}

/* durante a captura */
.obturador.capturando .miolo { transform: scale(.7); }
.obturador.capturando .progresso {
  animation: exposicao var(--exp, 2s) linear forwards;
}
@keyframes exposicao { to { stroke-dashoffset: 0; } }
```

```js
const el = document.querySelector('.obturador');
el.style.setProperty('--exp', '2s');   // mesmo valor do EXP
el.classList.add('capturando');
// ao terminar:
el.classList.remove('capturando');
```

### Progresso real (vindo do servidor)

Em vez da animação por tempo, controle o anel direto com a porcentagem:

```js
progresso.style.strokeDashoffset = 100 - pct;   // pct de 0 a 100
```

### Spinner (duração desconhecida)

```css
.obturador.carregando .progresso {
  stroke-dasharray: 25 75;
  animation: giro 1s linear infinite;
}
@keyframes giro { to { transform: rotate(270deg); } }
```

## Sprite

<svg xmlns="http://www.w3.org/2000/svg" style="display:none">
<symbol id="i-wifi" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.7 16a5 5 0 0 1 6.6 0"/><circle cx="12" cy="19.4" r=".7"/></symbol>
<symbol id="i-camera" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l1.5-2h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.5"/></symbol>
<symbol id="i-onstepx" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><g transform="rotate(-30 13 9)"><rect x="6" y="6.5" width="14" height="5" rx="1.3"/><path d="M16.5 6.5v5"/></g><path d="M13 11.5v3.3"/><circle cx="13" cy="16.2" r="1.4"/><path d="M13 17.6L8.5 22M13 17.6L17.5 22M13 17.6V22"/></symbol>
<symbol id="i-foco" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><circle cx="12" cy="12" r="3"/></symbol>
<symbol id="i-rotator" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12a8 8 0 1 1-2.6-5.9"/><path d="M20 4v4h-4"/><circle cx="12" cy="12" r="2"/></symbol>
<symbol id="i-planetario" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5.2"/><g transform="rotate(-25 12 12)"><path d="M16.33 9.12A10 3.2 0 0 1 16.33 14.88M7.67 14.88A10 3.2 0 0 1 7.67 9.12M7.67 14.88A10 3.2 0 0 0 16.33 14.88"/></g></symbol>
<symbol id="i-mais" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/></symbol>
<symbol id="i-histograma" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4v16h16"/><path d="M7 17L9 12L11 15L14 7L16 14L18 11L19.5 16"/></symbol>
<symbol id="i-histograma-barras" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20h18"/><path d="M5.5 20v-5M9.5 20V8M13.5 20v-9M17.5 20V5"/></symbol>
<symbol id="i-plate-solve" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3L11.8 8.2L17 10L11.8 11.8L10 17L8.2 11.8L3 10L8.2 8.2z"/><circle cx="17.5" cy="17.5" r="3.8"/><path d="M15.6 17.6l1.4 1.5 2.7-2.9"/></symbol>
<symbol id="i-reticulo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r=".8"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/></symbol>
<symbol id="i-coordenadas" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><ellipse cx="12" cy="12" rx="4" ry="9"/></symbol>
<symbol id="i-enquadrar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="7" y="7" width="10" height="10" rx="1"/><path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/></symbol>
<symbol id="i-mosaico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/></symbol>
<symbol id="i-desktop" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></symbol>
<symbol id="i-ftp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 16v-5M7 13l2-2 2 2M15 11v5M13 14l2 2 2-2"/></symbol>
<symbol id="i-ajustes" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M10.08 4.85L10.30 2.35L13.70 2.35L13.92 4.85A7.4 7.4 0 0 1 17.23 6.77L19.51 5.70L21.21 8.65L19.15 10.08A7.4 7.4 0 0 1 19.15 13.92L21.21 15.35L19.51 18.30L17.23 17.23A7.4 7.4 0 0 1 13.92 19.15L13.70 21.65L10.30 21.65L10.08 19.15A7.4 7.4 0 0 1 6.77 17.23L4.49 18.30L2.79 15.35L4.85 13.92A7.4 7.4 0 0 1 4.85 10.08L2.79 8.65L4.49 5.70L6.77 6.77A7.4 7.4 0 0 1 10.08 4.85z"/></symbol>
<symbol id="i-tela-cheia" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></symbol>
<symbol id="i-recolher" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6l-6 6 6 6M19 6l-6 6 6 6"/></symbol>
<symbol id="i-obturador" viewBox="0 0 60 60" fill="none" stroke="currentColor" stroke-width="2"><circle cx="30" cy="30" r="27"/><circle cx="30" cy="30" r="22" fill="currentColor" stroke="none"/></symbol>
<symbol id="i-parametros" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></symbol>
<symbol id="i-exposicao" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="13.5" r="7.5"/><path d="M12 9.5v4l2.5 1.5M9.5 3h5"/></symbol>
<symbol id="i-download" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M4 19h16"/></symbol>
</svg>
