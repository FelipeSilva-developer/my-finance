/*
 * Contas em Dia: comportamento compartilhado.
 * - Alternância de tema (um único controle no cabeçalho).
 * - Diálogo único para modais e confirmações: [data-open-dialog], [data-close-dialog], data-fill-*, data-set-action.
 * - Formulários com data-confirm pedem confirmação antes de enviar.
 * - Campos condicionais: select[data-show-target] mostra/oculta um bloco.
 * Sem JavaScript, todos os formulários continuam funcionando (sem a etapa de confirmação).
 */
(function () {
  'use strict';

  var root = document.documentElement;

  /* ---------- Impressão ---------- */
  document.addEventListener('click', function (event) {
    if (event.target.closest('[data-print]')) {
      window.print();
    }
  });

  /* ---------- Tema ---------- */
  var themeToggle = document.getElementById('theme-toggle');

  function isLight() {
    return root.getAttribute('data-theme') === 'light';
  }

  function syncThemeToggle() {
    if (!themeToggle) return;
    themeToggle.textContent = isLight() ? 'Modo escuro' : 'Modo claro';
  }

  if (themeToggle) {
    themeToggle.addEventListener('click', function () {
      if (isLight()) {
        root.removeAttribute('data-theme');
        localStorage.setItem('theme', 'dark');
      } else {
        root.setAttribute('data-theme', 'light');
        localStorage.setItem('theme', 'light');
      }
      syncThemeToggle();
    });
  }
  syncThemeToggle();

  /* ---------- Diálogos ---------- */
  function openDialog(dialog, trigger) {
    dialog._trigger = trigger || null;
    if (typeof dialog.showModal === 'function') {
      dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
    }
  }

  function closeDialog(dialog) {
    if (typeof dialog.close === 'function') {
      dialog.close();
    } else {
      dialog.removeAttribute('open');
    }
  }

  // Devolve o foco ao gatilho quando o diálogo fecha (Escape, botão Cancelar ou confirmação).
  Array.prototype.forEach.call(document.querySelectorAll('dialog.app-dialog'), function (dialog) {
    dialog.addEventListener('close', function () {
      var trigger = dialog._trigger;
      dialog._trigger = null;
      if (trigger && document.body.contains(trigger)) {
        trigger.focus();
      }
    });
  });

  // Preenche o formulário do diálogo a partir dos atributos do gatilho.
  //   data-set-action="/conta/3/edit"        -> action do formulário
  //   data-fill-<name>="valor"               -> campo com name="<name>"
  //   data-text-<id>="texto"                 -> textContent do elemento com id="<id>" dentro do diálogo
  function fillDialog(dialog, trigger) {
    var form = dialog.querySelector('form');
    var action = trigger.getAttribute('data-set-action');
    if (form && action !== null) {
      form.setAttribute('action', action);
    }
    Array.prototype.forEach.call(trigger.attributes, function (attr) {
      var name = attr.name;
      if (name.indexOf('data-fill-') === 0) {
        var field = form ? form.querySelector('[name="' + name.slice(10) + '"]') : null;
        if (field) field.value = attr.value;
      } else if (name.indexOf('data-text-') === 0) {
        var target = document.getElementById(name.slice(10));
        if (target && dialog.contains(target)) target.textContent = attr.value;
      }
    });
  }

  document.addEventListener('click', function (event) {
    var openBtn = event.target.closest('[data-open-dialog]');
    if (openBtn) {
      var dialog = document.getElementById(openBtn.getAttribute('data-open-dialog'));
      if (dialog) {
        fillDialog(dialog, openBtn);
        openDialog(dialog, openBtn);
      }
      return;
    }

    var closeBtn = event.target.closest('[data-close-dialog]');
    if (closeBtn) {
      var parent = closeBtn.closest('dialog');
      if (parent) closeDialog(parent);
    }
  });

  /* ---------- Confirmação de ações destrutivas ---------- */
  var confirmDialog = document.getElementById('dlg-confirmacao');
  var confirmText = document.getElementById('dlg-confirmacao-texto');
  var confirmYes = document.getElementById('dlg-confirmacao-ok');
  var pending = null;
  var bypass = null;

  if (confirmDialog && confirmText && confirmYes) {
    document.addEventListener('submit', function (event) {
      var form = event.target;
      if (!(form instanceof HTMLFormElement) || !form.hasAttribute('data-confirm')) return;
      if (bypass === form) {
        bypass = null;
        return;
      }
      event.preventDefault();
      pending = { form: form, trigger: event.submitter || null };
      confirmText.textContent = form.getAttribute('data-confirm');
      confirmYes.textContent = form.getAttribute('data-confirm-label') || 'Confirmar';
      openDialog(confirmDialog, pending.trigger);
    }, true);

    confirmYes.addEventListener('click', function () {
      if (!pending) return;
      var form = pending.form;
      pending = null;
      bypass = form;
      closeDialog(confirmDialog);
      if (typeof form.requestSubmit === 'function') {
        form.requestSubmit();
      } else {
        form.submit();
      }
    });

    confirmDialog.addEventListener('close', function () {
      pending = null;
    });
  }

  /* ---------- Cor padrão de conta ---------- */
  // Mesmo valor do padrão do backend (app/blueprints/accounts.py e app/models.py).
  // Fica aqui, e não no HTML, para que os templates não carreguem cores literais.
  var DEFAULT_ACCOUNT_COLOR = '#2563eb';
  Array.prototype.forEach.call(document.querySelectorAll('input[type="color"][data-default-color]'), function (input) {
    input.value = DEFAULT_ACCOUNT_COLOR;
  });

  /* ---------- Campos condicionais ---------- */
  // <select data-show-target="bloco" data-show-when="parcelado"> mostra o bloco só com esse valor.
  function syncConditional(select) {
    var target = document.getElementById(select.getAttribute('data-show-target'));
    if (!target) return;
    target.hidden = select.value !== select.getAttribute('data-show-when');
  }

  Array.prototype.forEach.call(document.querySelectorAll('select[data-show-target]'), function (select) {
    syncConditional(select);
    select.addEventListener('change', function () {
      syncConditional(select);
    });
  });

  /* ---------- Abas roláveis (barra oculta) ----------
   * A barra de rolagem fica escondida; a navegação continua com:
   * - arrastar com o mouse (clique e arraste para os lados);
   * - roda do mouse (vertical vira horizontal);
   * - toque, trackpad e teclado (nativos do navegador).
   * Um arraste não dispara o clique do link sob o cursor.
   */
  var tabsNav = document.querySelector('.tabs-navigation');
  if (tabsNav) {
    var drag = null;
    var suppressClick = false;

    tabsNav.addEventListener('mousedown', function (event) {
      if (event.button !== 0) return;
      drag = { x: event.clientX, left: tabsNav.scrollLeft, moved: false };
    });

    window.addEventListener('mousemove', function (event) {
      if (!drag) return;
      var dx = event.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) > 4) {
        drag.moved = true;
        tabsNav.classList.add('is-dragging');
      }
      if (drag.moved) {
        tabsNav.scrollLeft = drag.left - dx;
        event.preventDefault();
      }
    });

    window.addEventListener('mouseup', function () {
      if (!drag) return;
      if (drag.moved) {
        suppressClick = true;
        setTimeout(function () { suppressClick = false; }, 0);
      }
      tabsNav.classList.remove('is-dragging');
      drag = null;
    });

    tabsNav.addEventListener('click', function (event) {
      if (suppressClick) {
        event.preventDefault();
        event.stopPropagation();
      }
    }, true);

    tabsNav.addEventListener('wheel', function (event) {
      var canScroll = tabsNav.scrollWidth > tabsNav.clientWidth;
      if (!canScroll || Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
      tabsNav.scrollLeft += event.deltaY;
      event.preventDefault();
    }, { passive: false });
  }
})();
