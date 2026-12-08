// Melhorias progressivas do painel: instalação e funcionamento offline do "casco".
(function () {
  "use strict";

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {
        /* Sem service worker o painel continua funcionando normalmente. */
      });
    });
  }

  var convite = null;
  var botao = document.querySelector("[data-instalar]");

  window.addEventListener("beforeinstallprompt", function (evento) {
    evento.preventDefault();
    convite = evento;
    if (botao) {
      botao.hidden = false;
    }
  });

  if (botao) {
    botao.addEventListener("click", function () {
      if (!convite) {
        return;
      }
      convite.prompt();
      convite.userChoice.finally(function () {
        convite = null;
        botao.hidden = true;
      });
    });
  }

  window.addEventListener("appinstalled", function () {
    convite = null;
    if (botao) {
      botao.hidden = true;
    }
  });
})();
