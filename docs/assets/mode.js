const compare = document.querySelector("#desk");
const ask = document.querySelector("#ask");
const buttons = document.querySelectorAll("[data-desk]");
function choose() {
  const financial = ["#desk", "#compare", "#result"].includes(location.hash);
  compare.hidden = !financial;
  ask.hidden = financial;
  for (const button of buttons)
    button.setAttribute(
      "aria-pressed",
      String(button.dataset.desk === (financial ? "desk" : "ask")),
    );
}
for (const button of buttons)
  button.addEventListener("click", () => {
    history.replaceState(null, "", "#" + button.dataset.desk);
    choose();
  });
window.addEventListener("hashchange", choose);
choose();
