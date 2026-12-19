const fields = [...document.querySelectorAll("textarea")];
function sync(field) {
  const print = field.nextElementSibling;
  if (field.value.trim()) {
    print.textContent = field.value;
    print.classList.add("filled");
  } else {
    print.replaceChildren(...Array.from({length:field.rows}, () => document.createElement("i")));
    print.classList.remove("filled");
  }
}
for (const field of fields) field.addEventListener("input", () => sync(field));
window.addEventListener("beforeprint", () => fields.forEach(sync));
const save = document.getElementById("save");
save.hidden = false;
save.onclick = () => {
  const answers = fields.map((field,i) => [
    (i+1)+". "+field.labels[0].textContent,
    field.closest("section").querySelector("p").textContent,
    field.value
  ].join("\n"));
  const body = [document.querySelector("h1").textContent, document.querySelector("footer a").textContent, ...answers].join("\n\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([body], {type:"text/plain;charset=utf-8"}));
  a.download = "transit-"+document.documentElement.lang+"-answers.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
};
