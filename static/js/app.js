/* StudyDesk 基础交互：删除等危险操作二次确认（供后续阶段表单复用） */

(function () {
  "use strict";

  document.addEventListener("submit", function (event) {
    var form = event.target.closest("form[data-confirm]");
    if (!form) {
      return;
    }
    var message = form.getAttribute("data-confirm") || "确认执行该操作？";
    if (!window.confirm(message)) {
      event.preventDefault();
    }
  });

  document.addEventListener("click", function (event) {
    var trigger = event.target.closest("a[data-confirm], button[data-confirm]");
    if (!trigger) {
      return;
    }
    var message = trigger.getAttribute("data-confirm") || "确认执行该操作？";
    if (!window.confirm(message)) {
      event.preventDefault();
    }
  });
})();
