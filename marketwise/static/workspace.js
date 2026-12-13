const method = document.querySelector("#method");
function showMethod() {
  method.open = true;
  method.querySelector("summary").focus({ preventScroll: true });
}

document.querySelector("[data-method]").addEventListener("click", showMethod);
if (location.hash === "#method") showMethod();

const loading = document.querySelector(".loading");
for (const form of document.forms) {
  form.addEventListener("submit", (event) => {
    if (form.hasAttribute("aria-busy")) {
      event.preventDefault();
      return;
    }
    form.setAttribute("aria-busy", "true");
    form.querySelector("button").disabled = true;
    loading.hidden = false;
  });
}

window.addEventListener("pageshow", () => {
  for (const form of document.forms) {
    form.removeAttribute("aria-busy");
    form.querySelector("button").disabled = false;
  }
  if (loading) loading.hidden = true;
});
