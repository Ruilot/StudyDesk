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

  // 资料表单：按所选类型显示对应字段
  var materialForm = document.querySelector("form[data-material-form]");
  if (materialForm) {
    var groups = materialForm.querySelectorAll("[data-kind-field]");
    var radios = materialForm.querySelectorAll('input[name="kind"]');

    var syncFields = function () {
      var checked = materialForm.querySelector('input[name="kind"]:checked');
      var kind = checked ? checked.value : "";
      Array.prototype.forEach.call(groups, function (group) {
        var kinds = (group.getAttribute("data-kind-field") || "").split(" ");
        group.hidden = kind !== "" && kinds.indexOf(kind) === -1;
      });
    };

    Array.prototype.forEach.call(radios, function (radio) {
      radio.addEventListener("change", syncFields);
    });
    syncFields();
  }
})();
