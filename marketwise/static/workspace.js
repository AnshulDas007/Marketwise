const method = document.querySelector("#method");
function showMethod() {
  method.open = true;
  method.querySelector("summary").focus({ preventScroll: true });
}

document.querySelector("[data-method]").addEventListener("click", showMethod);
if (location.hash === "#method") showMethod();

// The native select still supplies the form value and works on its own without JavaScript.
function glassPicker(select) {
  const label = select.labels[0];
  const trigger = document.createElement("button");
  const menu = document.createElement("ul");
  const choices = Array.from(select.options).filter(option => !option.disabled);
  trigger.type = "button";
  trigger.id = select.id + "-trigger";
  trigger.className = "picker glass";
  trigger.setAttribute("role", "combobox");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-required", String(select.required));
  if (select.hasAttribute("aria-describedby")) {
    trigger.setAttribute("aria-describedby", select.getAttribute("aria-describedby"));
  }
  label.htmlFor = trigger.id;
  label.id = select.id + "-label";
  menu.id = select.id + "-menu";
  menu.className = "picker-menu glass";
  menu.hidden = true;
  menu.setAttribute("role", "listbox");
  menu.setAttribute("aria-labelledby", label.id);
  trigger.setAttribute("aria-controls", menu.id);

  const items = choices.map((option, index) => {
    const item = document.createElement("li");
    item.id = menu.id + "-" + index;
    item.setAttribute("role", "option");
    item.textContent = option.label;
    item.addEventListener("pointermove", event => {
      if (event.pointerType === "mouse" && active !== index) highlight(index);
    });
    item.addEventListener("click", () => choose(index));
    menu.append(item);
    return item;
  });
  select.after(trigger, menu);
  select.hidden = true;

  let active = 0;
  function sync() {
    trigger.textContent = select.selectedOptions[0].label;
    items.forEach((item, index) => {
      item.setAttribute("aria-selected", String(choices[index].selected));
    });
    trigger.removeAttribute("aria-invalid");
  }

  function highlight(index) {
    items[active].classList.remove("highlight");
    active = Math.max(0, Math.min(items.length - 1, index));
    items[active].classList.add("highlight");
    trigger.setAttribute("aria-activedescendant", items[active].id);
    items[active].scrollIntoView({ block: "nearest" });
  }

  function open() {
    trigger.focus({ preventScroll: true });
    menu.hidden = false;
    trigger.setAttribute("aria-expanded", "true");
    const box = trigger.getBoundingClientRect();
    const below = window.innerHeight - box.bottom;
    menu.classList.toggle("above", below < menu.offsetHeight + 16 && box.top > below);
    highlight(choices.findIndex(option => option.selected));
  }

  function close() {
    menu.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    trigger.removeAttribute("aria-activedescendant");
  }

  function choose(index) {
    select.value = choices[index].value;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    close();
    trigger.focus({ preventScroll: true });
  }

  trigger.addEventListener("click", () => menu.hidden ? open() : close());
  trigger.addEventListener("keydown", event => {
    if (event.key === "Tab") {
      close();
      return;
    }
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const key = event.key;
    if (key === "Escape") {
      close();
    } else if (key === "Enter" || key === " ") {
      if (menu.hidden) open();
      else choose(active);
    } else if (key === "ArrowDown" || key === "ArrowUp") {
      if (menu.hidden) open();
      else highlight(active + (key === "ArrowDown" ? 1 : -1));
    } else if (key === "Home" || key === "End") {
      if (menu.hidden) open();
      highlight(key === "Home" ? 0 : items.length - 1);
    } else if (key.length === 1) {
      const index = choices.findIndex(option => option.label.toLowerCase().startsWith(key.toLowerCase()));
      if (index < 0) return;
      if (menu.hidden) open();
      highlight(index);
    } else {
      return;
    }
    event.preventDefault();
  });
  document.addEventListener("pointerdown", event => {
    if (!select.parentElement.contains(event.target)) close();
  });
  document.addEventListener("focusin", event => {
    if (!select.parentElement.contains(event.target)) close();
  });
  select.addEventListener("invalid", event => {
    event.preventDefault();
    trigger.setAttribute("aria-invalid", "true");
    trigger.focus();
    open();
  });
  select.addEventListener("change", sync);
  window.addEventListener("pageshow", () => {
    close();
    sync();
  });
  sync();
}

document.querySelectorAll(".choice select").forEach(glassPicker);

const loading = document.querySelector(".loading");
for (const form of document.forms) {
  form.addEventListener("submit", (event) => {
    if (form.hasAttribute("aria-busy")) {
      event.preventDefault();
      return;
    }
    form.setAttribute("aria-busy", "true");
    form.querySelector(".button-md").disabled = true;
    loading.hidden = false;
  });
}

window.addEventListener("pageshow", () => {
  for (const form of document.forms) {
    form.removeAttribute("aria-busy");
    form.querySelector(".button-md").disabled = false;
  }
  if (loading) loading.hidden = true;
});
