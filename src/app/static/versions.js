// beam2ac · asistente de versiones de Automation: ver qué programas de un coche no se reconocen, convertirlo
// con la versión más parecida, comprobarlo en el juego y aceptarla para todos los coches (o retirarla).
"use strict";

const VERSION_CHECKS = {
  carga: "El coche carga en Assetto Corsa", avanza: "Arranca y avanza con normalidad", frena: "Frena con normalidad",
  cambia: "Cambia de marcha con normalidad", choca: "Los choques y bordillos se sienten normales", volante: "El volante y las manos se mueven bien",
};

async function versionsDialog(onClose) {
  const pid = CURRENT;
  if (!pid) return;
  const dlg = el("dialog", { class: "massdlg verdlg", "aria-label": "Versiones de Automation" });
  const close = () => { dlg.close(); dlg.remove(); };
  dlg.addEventListener("close", () => { dlg.remove(); if (onClose) onClose(); });
  const msg = el("p", { class: "small", role: "alert" });
  const say = (t, cls = "warn") => { msg.textContent = t; msg.className = "small " + cls; };
  const post = async (path, body, done) => {
    try { await api(path, body); await draw(); if (done) say(done, "ok"); } catch (e) { say(e.message); }
  };
  const step = (title, ...content) => el("section", { class: "verstep" }, el("h4", {}, title), ...content);
  async function draw() {
    const v = await api(`/api/versions?project=${encodeURIComponent(pid)}`);
    const items = v.unverified;
    const using = items.some((s) => s.used);
    const boxes = Object.entries(VERSION_CHECKS).map(([id, text]) => el("label", { class: "opt" },
      el("input", { type: "checkbox", name: id, disabled: !v.exported, onchange: () => { acceptBtn.disabled = !v.exported || !boxes.every((b) => b.firstChild.checked); } }), ` ${text}`));
    const acceptBtn = el("button", { type: "button", class: "primary", disabled: true, onclick: () => {
      if (!confirm("Esta versión se aceptará para todos tus coches, sin marcarlos como «sin verificar». ¿Continuar?")) return;
      post("/api/versions/accept", { project: pid, confirm: true, checks: Object.fromEntries(boxes.map((b) => [b.firstChild.name, b.firstChild.checked])) }, "Versión aceptada.");
    } }, "Aceptar para todos los coches");
    const found = items.length ? [
      step("1. Qué ha cambiado",
        el("p", { class: "small" }, "Versión que declara el coche: ", el("strong", {}, v.exporter_version || "—")),
        el("ul", { class: "small" }, items.map((s) => el("li", {}, el("code", {}, s.file), " · ",
          s.nearest ? el("span", {}, "se parece a ", el("strong", {}, s.version || "—"), ` · funciones distintas: ${s.changed} / ${s.functions}`) : "programa nuevo, sin versión parecida (se ignora)",
          s.diff ? el("details", {}, el("summary", {}, "Ver las líneas que cambian"), el("pre", { class: "log" }, s.diff)) : null)))),
      step("2. Convertir con la versión parecida",
        el("p", { class: "small" }, using ? "Activado en este proyecto: el coche se marca como «sin verificar»." : "Mientras no lo actives, este coche no se puede exportar."),
        el("button", { type: "button", class: "secondary", onclick: () => {
          if (!using && !confirm("Se usarán las reglas de la versión más parecida sin haberlas comprobado: el coche puede conducir mal. ¿Continuar?")) return;
          post("/api/unverified", { project: pid, allow: !using, confirm: !using }, "Guardado. Vuelve a ejecutar las etapas o la conversión guiada.");
        } }, using ? "Dejar de usar la versión parecida" : "Convertir de todos modos (sin verificar)")),
      step("3. Probar en Assetto Corsa",
        el("p", { class: "small" }, v.exported ? "Ya hay una exportación hecha así. Condúcela y marca lo que funcione." : "Primero exporta el coche (conversión guiada o «Exportar») con la opción de arriba activada. Si faltan datos, no se podrá exportar."),
        ...boxes),
      step("4. Aceptar", el("p", { class: "small" }, "Solo se activa con las seis comprobaciones marcadas. Puedes retirarlo cuando quieras."), acceptBtn),
    ] : [el("div", { class: "notice ok" }, "Todos los programas de este coche se reconocen: no hay nada que aceptar.")];
    dlg.replaceChildren(...[
      el("h3", {}, "Versiones de Automation"),
      v.analysed ? null : el("div", { class: "notice warning" }, "Ejecuta primero las etapas de este coche para poder analizarlo."),
      el("div", {}, v.analysed ? found : []),
      step("Versiones que has aceptado", v.accepted.length ? el("ul", { class: "small" }, v.accepted.map((a) => el("li", {},
        el("code", {}, a.file), ` → ${a.version || "—"} (${a.date}) `,
        el("button", { type: "button", class: "secondary small", onclick: () => { if (confirm("¿Retirar esta aceptación? Los coches que la usan volverán a quedar sin verificar.")) post("/api/versions/revoke", { id: a.id, confirm: true }, "Aceptación retirada."); } }, "Retirar"))))
        : el("p", { class: "muted small" }, "Ninguna todavía.")),
      el("p", { class: "muted small" }, "Guía para mantener el programa: knowledge_base/md/09_Mantenimiento_de_versiones.md"),
      msg, el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: close }, "Cerrar"))].filter(Boolean));  // replaceChildren escribiría «null»
  }
  dlg.append(el("h3", {}, "Versiones de Automation"), skeleton(4, "Cargando…"));
  document.body.append(dlg); dlg.showModal();
  try { await draw(); } catch (e) { dlg.replaceChildren(el("div", { class: "notice err" }, e.message), el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: close }, "Cerrar"))); }
}
$("btn-versions").addEventListener("click", () => versionsDialog(() => { if (CURRENT) openProject(CURRENT); }));
