// Apply the saved theme before the first paint (names match src/lib/themes.ts).
// A file rather than an inline script so the Content-Security-Policy can stay "script-src 'self'".
(function () {
  var fams = ["classic", "gold", "bull"], retired = { terminal: "gold", ledger: "bull", bluechip: "classic" };
  var f = "classic", m = "system";
  try {
    var sf = localStorage.getItem("tw-family"), sm = localStorage.getItem("tw-mode"), old = localStorage.getItem("tw-theme");
    if (retired[sf]) sf = retired[sf];
    if (fams.indexOf(sf) >= 0) f = sf;
    if (sm === "light" || sm === "dark" || sm === "system") m = sm;
    else if (old === "light" || old === "dark") m = old;
  } catch (e) {}
  var dark = m === "dark" || (m === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = f + (dark ? "-dark" : "-light");
  if (dark) document.documentElement.classList.add("dark");
})();
