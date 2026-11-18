# Stellarium Web Engine local

Fonte oficial: https://github.com/Stellarium/stellarium-web-engine , commit `2103935134e09ba1715171241769fce03cebebe4`.

`source.tar.gz` preserva o código correspondente ao binário distribuído, os arquivos de licença do upstream e os ajustes de build. `origin.json` registra os hashes. Runtime e dados ficam em `frontend/vendor/stellarium/`; não há dependência do site público do Stellarium em execução.

Compilação realizada em laboratório Windows isolado, com Emscripten 1.39.20, Python portátil 3.9.13 e SCons 4.9.1. O script `build-engine-windows.py` registra o processo e espera uma pasta de laboratório com `source/`, `emsdk/`, `python39/` e `build-tools/`; não é instalador do Astroberry. Não executar automaticamente no Pi.

Ajustes: caminhos POSIX nos arquivos de resposta do linker; opções de link do Emscripten em vez do MSVC; Python explícito no gerador de assets; normalização de quebras de linha dos shaders; flag opcional `autoRender=false` para a PWA controlar renderização e gestos. A lógica astronômica do motor não foi substituída. Arquivos upstream anteriores aos ajustes foram preservados com sufixo `.astroberry-original`.

Catálogos incluídos: dados de demonstração upstream de estrelas até magnitude 7, objetos de céu profundo, cultura ocidental e Via Láctea. Não é uma cópia de toda a base Gaia ou do conteúdo do site Stellarium Web. Os créditos e licenças originais foram preservados. Licença do motor: AGPL-3.0 conforme arquivo original distribuído.
