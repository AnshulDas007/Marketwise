const choices = document.getElementById("scenario");
let current = document.getElementById("choose");

function showStep(next) {
  current.hidden = true;
  current = next;
  current.hidden = false;
  current.querySelector("h1").focus({preventScroll: true});
}

document.getElementById("begin").addEventListener("click", () => {
  const id = choices.value;
  showStep(document.getElementById(id + "-questions") || document.getElementById(id + "-plan"));
});
for (const button of document.querySelectorAll("[data-next]")) {
  button.addEventListener("click", () => showStep(document.getElementById(button.dataset.next)));
}
