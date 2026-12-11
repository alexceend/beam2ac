// beam2ac · conversión guiada: una pregunta por pantalla sobre las mismas piezas que el Pipeline
// (etapas, editores 3D, detalles, extras y exportación). No añade rutas al servidor. Se carga tras desktop.js.
"use strict";

const GUIDED_STAGES = {
  source: "Leer los archivos del coche", physics: "Calcular la física", attributes: "Revisar los datos",
  geometry: "Medir la forma del coche", draft: "Preparar los borradores", resolved_ini: "Escribir la configuración de Assetto Corsa",
  report: "Redactar el informe", model: "Construir el modelo 3D",
};
const GUIDED_STATE = {
  "en curso": ["run", "En marcha"], "caché": ["hecha", "Terminado"], hecha: ["hecha", "Terminado"],
  FALLO: ["fallo", "Ha fallado"], omitida: ["omitida", "Omitido"],
};
let GUIDED = null;  // asistente abierto (o null)
const fullCarId = (v) => (v.startsWith("beam2ac_") ? v : `beam2ac_${v}`);  // igual que el servidor

// lista «nombre + punto de estado» de las etapas; update(log) la refresca con el registro de la tarea
function guidedStages() {
  const items = {};
  const list = el("ul", { class: "jrows g-stages", "aria-live": "polite" }, Object.entries(GUIDED_STAGES).map(([id, name]) => {
    const dot = el("span", { class: "dot no_ejecutada", "aria-hidden": "true" }), st = el("span", { class: "st" }, "Sin empezar");
    const li = el("li", {}, dot, el("span", {}, name), st);
    items[id] = { li, dot, st };
    return li;
  }));
  list.update = (log) => {
    for (const [id, x] of jobRows(log)) {
      const it = items[id];
      if (!it) continue;
      const [cls, txt] = GUIDED_STATE[x.state];
      it.li.className = cls; it.dot.className = `dot ${cls}`;
      if (it.st.textContent !== txt) it.st.textContent = txt;
    }
  };
  return list;
}

// (i): la explicación se ve al pasar el ratón, al enfocar con el teclado o al tocar
function guidedHint(id, text) {
  return el("span", { class: "g-hint" },
    el("button", { type: "button", class: "g-hint-btn", "aria-label": "Ayuda", "aria-describedby": id }, "i"),
    el("span", { class: "g-tip", role: "tooltip", id }, text));
}
function guidedField(name, label, control, hint) {
  control.id = `g-${name}`;
  if (!control.name) control.name = name;
  return el("div", { class: "g-field" }, el("div", { class: "g-label" }, el("label", { for: control.id }, label), guidedHint(`g-h-${name}`, hint)), el("div", { class: "g-control" }, control));
}

function openGuided() {
  if (!CURRENT || !DETAIL || GUIDED) return;
  const pid = CURRENT;
  const G = GUIDED = { alive: true, index: 0, wheel: null, busy: false, job: null, finished: false };

  const rail = el("ol", { class: "g-rail" });
  const title = el("h2", { tabindex: "-1" });
  const lead = el("p", { class: "g-lead" });
  const body = el("div", { class: "g-body" });
  const msg = el("div", { class: "g-msg", role: "alert" });
  const back = el("button", { type: "button", class: "secondary", onclick: () => move(-1) }, "Atrás");
  const next = el("button", { type: "button", class: "primary g-next", onclick: () => move(1) }, "Siguiente");
  const form = el("form", { class: "g-form", novalidate: true, onsubmit: (e) => e.preventDefault() }, body);
  // solo antes de empezar: más adelante «Salir» guarda y confirma, esto no
  const adv = el("button", { type: "button", class: "secondary", onclick: () => { if (G.busy) return; setSimple(false); close(); } }, "Abrir en vista avanzada");
  const dlg = el("dialog", { class: "g-dialog", "aria-label": "Conversión guiada" },
    el("header", { class: "g-top" }, el("strong", {}, "Conversión guiada"), el("span", { class: "muted" }, pid),
      adv,
      el("button", { type: "button", class: "secondary", onclick: () => askClose() }, "Salir")),
    el("nav", { class: "g-nav", "aria-label": "Pasos" }, rail),
    el("main", { class: "g-main" }, title, lead, form),
    el("footer", { class: "g-foot" }, back, msg, next));

  const say = (text, cls = "warn") => { msg.textContent = text || ""; msg.className = `g-msg ${cls}`; };
  const setBusy = (on) => { G.busy = on; back.disabled = next.disabled = adv.disabled = on; };

  async function close() {
    if (!G.alive) return;
    G.alive = false; GUIDED = null; dlg.close(); dlg.remove();
    if (CURRENT !== pid) return;
    const simple = document.body.classList.contains("simple");
    await openProject(pid);
    setSimple(simple);
  }
  async function askClose() {
    if (G.exiting) return;  // un segundo «Salir» mientras se guarda no hace nada
    G.exiting = true;
    try { await confirmClose(); } finally { G.exiting = false; }
  }
  async function confirmClose() {
    const text = G.busy ? "El trabajo sigue en segundo plano. ¿Salir de la conversión guiada?"
      : "¿Salir de la conversión guiada? Lo que ya se ha guardado se conserva en el proyecto; las opciones de los extras se perderán.";
    if (!G.finished && !confirm(text)) return;
    const step = steps[G.index];
    if (!G.busy && step.save) {
      let saved = false;
      setBusy(true);
      try { saved = await step.save(); } catch (e) { say(e.message); }
      setBusy(false);
      if (!saved && !confirm("No se han podido guardar los últimos cambios. ¿Salir igualmente?")) return;
    }
    close();
  }
  // Esc sobre una «i» solo cierra su explicación, sin perder el foco
  dlg.addEventListener("keydown", (e) => {
    const hint = e.key === "Escape" && e.target.closest(".g-hint");
    if (hint && !hint.classList.contains("closed")) { e.preventDefault(); hint.classList.add("closed"); }
  });
  for (const type of ["focusout", "click"]) dlg.addEventListener(type, (e) => { const h = e.target.closest(".g-hint"); if (h) h.classList.remove("closed"); });
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); askClose(); });
  dlg.addEventListener("close", () => { if (G.alive) dlg.showModal(); });  // un segundo Esc del navegador no cierra sin preguntar

  // lanza una tarea del servidor y resuelve {status, result, error} cuando termina
  function runJob(path, request, list) {
    return new Promise(async (resolve) => {
      const done = (status, r, error) => {
        G.job = null;
        if (!G.alive && CURRENT === pid) openProject(pid);
        resolve({ status, result: r && r.result, error: (r && r.error) || error });
      };
      const opts = { light: true, after: done, progress: (r) => list.update(r.log) };
      if (path === "export") { startExport(request, { ...opts, onStart: (job) => { G.job = job.id; } }); return; }
      try { const job = await api(path, request); G.job = job.id; trackJob(job, pid, opts); }
      catch (e) { done("fallida", null, e.message); }
    });
  }
  const cancelButton = () => el("button", { type: "button", class: "secondary", onclick: async (e) => {
    if (!G.job) return;
    const b = e.currentTarget; b.disabled = true;
    try { await api("/api/cancel", { job: G.job }); b.textContent = "Cancelando al terminar la etapa en curso…"; }
    catch (err) { say(err.message); b.disabled = false; } } }, "Cancelar");
  const failure = (text, detail) => el("div", { class: "notice err" }, el("strong", {}, text),
    detail ? el("details", {}, el("summary", {}, "Detalle técnico"), el("pre", { class: "log" }, detail)) : null);

  // ejecuta las etapas (con el modelo 3D) mostrando solo nombre y estado; true si todas terminaron bien
  async function runStages(box) {
    const list = guidedStages(), cancel = cancelButton(), out = el("div", {});
    box.replaceChildren(list, el("div", { class: "actions" }, cancel), out);
    const was = G.busy;
    setBusy(true);
    const r = await runJob("/api/run", { project: pid, with_model: true }, list);
    setBusy(was); cancel.hidden = true;
    const bad = (DETAIL.stages || []).filter((s) => s.status !== "ok" && s.status !== "cached");
    if (r.status === "hecha" && !bad.length && hasModel()) return true;
    out.replaceChildren(failure(r.status === "cancelada" ? "Se ha cancelado." : "No se ha podido preparar el coche.",
      r.error || bad.map((s) => `${s.name}: ${s.error || s.status}`).join("\n")));
    return false;
  }

  // ---------------------------------------------------------------- pasos
  const stepPrepare = {
    id: "prepare", name: "Preparar el coche", title: "Preparando tu coche",
    lead: "Se leen los archivos, se calcula la física y se construye el modelo 3D. Puede tardar unos minutos; no tienes que hacer nada.",
    async enter(p) {
      if (G.prepared) return;
      next.hidden = true;
      const retry = (label) => el("button", { type: "button", class: "primary", onclick: () => stepPrepare.enter(p) }, label);
      if (!acRoot()) {
        p.replaceChildren(el("div", { class: "notice err" }, AC_MSG), el("div", { class: "actions" },
          el("button", { type: "button", class: "secondary", onclick: () => $("dlg-settings").showModal() }, "Abrir Ajustes"), retry("Ya está, continuar")));
        return;
      }
      const box = el("div", {});
      p.replaceChildren(box);
      if (!(await runStages(box))) {
        const be = DETAIL.best_effort ? null : el("button", { type: "button", class: "secondary", onclick: async () => {
          try { if (await enableBestEffort(pid)) { DETAIL.best_effort = true; stepPrepare.enter(p); } } catch (e) { say(e.message); } } }, "Continuar en modo mejor esfuerzo");
        box.append(el("div", { class: "actions" }, retry("Volver a intentarlo"), be),
          be ? el("p", { class: "muted small" }, "El modo mejor esfuerzo completa con estimaciones lo que no se puede leer del coche y exporta igualmente, con un aviso de que puede no ser fiel.") : null);
        return;
      }
      const guessed = (DETAIL.scripts && DETAIL.scripts.unverified) || [];
      const using = guessed.some((s) => s.used);
      const changes = el("details", {}, el("summary", {}, "Detalle técnico"),
        el("ul", {}, guessed.map((s) => el("li", {}, el("code", {}, s.file), ` ${s.changed} / ${s.functions}`))));
      const choose = async (allow) => {
        if (allow && !confirm("Se usarán las reglas de la versión más parecida sin haberlas comprobado: el coche puede conducir mal. ¿Continuar?")) return;
        try { await api("/api/unverified", { project: pid, allow, confirm: allow }); G.prepared = false; stepPrepare.enter(p); } catch (e) { say(e.message); }
      };
      if (guessed.length) {
        box.append(el("div", { class: "notice warning" }, el("strong", {}, "Este coche viene de una versión de Automation que no está comprobada."),
          el("p", {}, using ? "Se está convirtiendo con la versión más parecida. Pruébalo bien en el juego."
            : "Parte de sus programas internos es distinta de las versiones conocidas. Puedes intentar convertirlo usando la versión más parecida."),
          changes),
          el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => choose(!using) }, using ? "Dejar de usar la versión parecida" : "Convertir de todos modos (sin verificar)"),
            el("button", { type: "button", class: "secondary", onclick: () => versionsDialog(() => { G.prepared = false; if (G.alive) stepPrepare.enter(p); }) }, "Abrir el asistente de versiones")));
      }
      const errors = (DETAIL.precheck && DETAIL.precheck.errors) || [];
      if (errors.length) {
        box.append(el("div", { class: "notice err" }, el("strong", {}, "Faltan datos para poder convertir este coche."),
          el("p", {}, "El conversor no ha podido deducirlos solo. Complétalos en el editor de atributos y vuelve a empezar la conversión guiada."),
          el("ul", {}, errors.map((b) => el("li", {}, el("code", {}, b.target.replace(/^ac:/, "")), " ", b.detail)))),
          el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: async () => { await close(); setSimple(false); selectTab("atributos"); } }, "Abrir el editor de atributos"), retry("Volver a comprobar")));
        return;
      }
      G.prepared = true; next.hidden = false;
      box.append(el("div", { class: "notice ok" }, "El coche está preparado. Pulsa «Siguiente»."));
    },
  };

  const stepWheel = {
    id: "wheel", name: "Volante", title: "¿El coche tiene volante?",
    lead: "Si lo tiene, podrás comprobar que se ha elegido la pieza correcta y colocar las manos del piloto.",
    enter(p) {
      const detail = el("div", {});
      const show = async () => {
        if (!G.wheel) { detail.replaceChildren(el("p", { class: "muted" }, "Se saltarán los ajustes del volante y de las manos. El conversor sigue como siempre: si detecta un volante en el modelo, lo incluirá.")); return; }
        detail.replaceChildren(skeleton(2, "Buscando el volante…"));
        let info = null, error = "";
        try { info = await api(`/api/steering?project=${encodeURIComponent(pid)}`); } catch (e) { error = e.message; }
        if (!G.wheel || !detail.isConnected) return;
        if (info && info.profile) {
          detail.replaceChildren(el("div", { class: "notice ok" }, "Este coche ya trae el volante configurado. No tienes que elegir nada: pulsa «Siguiente»."));
          return;
        }
        const found = info && (info.saved || info.auto);
        detail.replaceChildren(
          error ? el("div", { class: "notice warning" }, error)
            : el("div", { class: "notice " + (found ? "ok" : "warning") }, found
              ? [el("strong", {}, info.saved ? "Volante elegido por ti: " : "Volante detectado: "), el("code", {}, found)]
              : "No se ha encontrado el volante automáticamente. Elígelo tú."),
          el("p", { class: "muted" }, "¿No estás seguro? Ábrelo: verás el aro en rojo y el resto de piezas que giran en naranja. Puedes añadir las que falten. Pulsa «Guardar», cierra la ventana y pulsa «Siguiente»."),
          el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => steeringDialog(() => { if (detail.isConnected) show(); }) }, "Ver o cambiar el volante")));
      };
      const choice = (value, label) => el("button", { type: "button", class: "g-choice", "aria-pressed": String(G.wheel === value), onclick: (e) => {
        G.wheel = value; for (const b of e.currentTarget.parentNode.children) b.setAttribute("aria-pressed", String(b === e.currentTarget));
        say(""); renderRail(); show(); } }, label);
      const run = el("div", {});
      p.replaceChildren(el("div", { class: "g-choices", role: "group", "aria-label": "¿El coche tiene volante?" }, choice(true, "Sí, tiene volante"), choice(false, "No tiene volante")), detail, run);
      stepWheel.run = run;
      if (G.wheel !== null) show();
    },
    async leave(dir) {
      if (dir < 0) return true;
      if (G.wheel === null) { say("Elige una de las dos respuestas."); return false; }
      if (!G.wheel) return true;
      await api("/api/steering", { project: pid, action: "enabled", enabled: true });
      title.textContent = "Aplicando el volante";
      if (!(await runStages(stepWheel.run))) return false;  // si nada ha cambiado, la caché lo resuelve en segundos
      if ((await api(`/api/cockpit?project=${encodeURIComponent(pid)}`)).model_has_wheel) return true;
      stepWheel.run.replaceChildren();
      say("No hay ningún volante en el modelo 3D. Pulsa «Ver o cambiar el volante» para elegirlo, o responde «No tiene volante».");
      return false;
    },
  };

  // pasos con editor 3D en un iframe: se guarda al salir si hay cambios
  const editor = (id, name, heading, text, page, global) => ({
    id, name, title: heading, lead: text, wide: true,
    enter(p) {
      p.replaceChildren(el("iframe", { class: "g-frame", title: heading, src: `/static/${page}?guided=1&project=${encodeURIComponent(pid)}` }));
    },
    async save() {
      const frame = this.panel.querySelector("iframe"), api3d = frame && frame.contentWindow[global];
      if (!api3d || !api3d.ready || !api3d.isDirty()) return true;
      await api3d.save(false);
      if (!api3d.isDirty()) return true;
      say("No se han podido guardar los cambios: mira el aviso en la columna derecha.");
      return false;
    },
    async leave() {
      if (!(await this.save())) return false;
      this.panel.replaceChildren();  // libera la vista 3D; al volver se recarga lo guardado
      return true;
    },
  });
  const stepCameras = editor("cameras", "Cámaras", "Coloca las cámaras",
    "1. Elige un punto en la lista de la derecha. 2. Arrástralo o usa las flechas. 3. Compruébalo con «Ver desde». Si te parece bien como está, pulsa «Siguiente»: los cambios se guardan solos.",
    "cockpit.html", "__cockpit");
  const stepHands = editor("hands", "Manos y volante", "Ajusta las manos y el volante",
    "Mueve la barra «Ángulo» o pulsa «Reproducir» para ver girar el volante. Si las manos no encajan, arrastra las bolas de colores. Si te parece bien, pulsa «Siguiente»: los cambios se guardan solos.",
    "animation.html", "__anim");
  stepHands.when = () => G.wheel === true;

  const stepData = {
    id: "data", name: "Datos del coche", title: "Datos del coche",
    lead: "Todo es opcional salvo el peso del piloto. Lo que dejes vacío lo rellena el conversor. Pasa el ratón por la «i» para saber qué es cada cosa.",
    async enter(p) {
      if (stepData.body) return;
      p.replaceChildren(skeleton(6, "Cargando…"));
      let info;
      try { info = await api(`/api/details?project=${encodeURIComponent(pid)}`); }
      catch (e) { p.replaceChildren(); say(e.message); p.append(el("div", {}, el("button", { type: "button", class: "secondary", onclick: () => { p.replaceChildren(); say(""); stepData.enter(p); } }, "Volver a intentarlo"))); return; }
      const s = info.saved || {}, l = info.last_export || {};
      const input = (name, extra = {}) => el("input", { name: `car_${name}`, value: s[name] ?? "", placeholder: l[name] ?? "", autocomplete: "off", ...extra });
      const idState = el("div", { class: "muted small", "aria-live": "polite" });
      let idTimer;
      const carId = el("input", { name: "car_id", required: true, pattern: "[a-z0-9_]+", maxlength: "64", autocomplete: "off",
        value: (DETAIL.last_export && DETAIL.last_export.car_id) || fullCarId(pid.toLowerCase().replace(/[^a-z0-9_]/g, "_")).slice(0, 64) });
      const checkId = () => {
        clearTimeout(idTimer);
        const v = carId.value.trim();
        carId.setCustomValidity(/^[a-z0-9_]*$/.test(v) ? "" : "Solo minúsculas, números y «_».");
        if (!carId.checkValidity()) { idState.textContent = carId.validationMessage; return; }
        idTimer = setTimeout(async () => {
          try {
            const r = await api(`/api/car_id?car_id=${encodeURIComponent(fullCarId(v))}`);
            if (v !== carId.value.trim()) return;
            idState.textContent = r.installed_at ? "Ya hay un coche instalado con este identificador: al instalar se sustituirá (el anterior se guarda en la papelera de beam2ac)." : (r.ok ? "" : r.reason);
          } catch (e) { idState.textContent = e.message; }
        }, 300);
      };
      carId.addEventListener("input", checkId);
      const desc = el("textarea", { name: "car_description", rows: "3", maxlength: "4000", placeholder: l.description ?? "" }, s.description ?? "");
      const cls = el("select", { name: "car_class" }, el("option", { value: "" }, "— sin clase —"), info.classes.map((c) => el("option", { value: c, selected: c === (s.class ?? l.class) }, c)));
      const image = { cover: null, logo: null, clear_cover: false, clear_logo: false };
      const picture = (kind, convert, initial, alt, style) => {
        const img = el("img", { class: "g-img", alt, style, src: initial || undefined, hidden: !initial });
        const file = el("input", { type: "file", name: `g_${kind}`, accept: "image/*", onchange: async () => {
          if (!file.files[0]) return;
          try { image[kind] = await convert(file.files[0]); image[`clear_${kind}`] = false; img.src = image[kind]; img.hidden = false; say(""); }
          catch (e) { say(e.message); } } });
        const remove = el("button", { type: "button", class: "secondary small", onclick: () => { image[kind] = null; image[`clear_${kind}`] = true; file.value = ""; img.hidden = true; } }, "Usar la automática");
        return { img, file, box: el("div", {}, file, img, remove) };
      };
      const cover = picture("cover", coverFromFile, info.cover || COVER_CACHE[pid], "Portada", "max-width:320px");
      const logo = picture("logo", logoFromFile, info.logo || "/static/logo-b2ac.png", "Logo", "width:64px");
      const coverBox = guidedField("cover", "Imagen de portada", cover.file, "La foto del coche en el menú del juego. Si no subes ninguna, se genera sola una vista del coche.");
      coverBox.querySelector(".g-control").append(cover.img, cover.box.lastChild);
      const logoBox = guidedField("logo", "Logo de la marca", logo.file, "Icono cuadrado junto al nombre del coche. Si no subes ninguno se usa el de beam2ac.");
      logoBox.querySelector(".g-control").append(logo.img, logo.box.lastChild);
      const idBox = guidedField("car_id", "Identificador (Car ID)", carId, "Nombre interno de la carpeta del coche en Assetto Corsa: minúsculas, números y «_». Se le antepone «beam2ac_» si falta.");
      idBox.querySelector(".g-control").append(idState);
      p.replaceChildren(
        guidedField("driver_mass", "Peso del piloto (kg)", el("input", { name: "driver_mass", type: "number", min: "0", max: "150", step: "any", required: true, value: String(DETAIL.driver_mass_kg) }), "Peso del conductor, que se suma al del coche. Cambia cómo acelera, frena y gira."),
        idBox,
        guidedField("car_name", "Nombre", input("name", { maxlength: "80" }), "El nombre que verás al elegir coche en Assetto Corsa."),
        guidedField("car_description", "Descripción", desc, "Texto de la ficha del coche dentro del juego."),
        guidedField("car_class", "Clase", cls, "Categoría para filtrar el coche en el menú (por ejemplo «street» = calle, «race» = carreras)."),
        guidedField("car_brand", "Marca", input("brand", { maxlength: "60" }), "Fabricante que aparece en la ficha."),
        guidedField("car_country", "País", input("country", { maxlength: "60" }), "País de origen que aparece en la ficha."),
        guidedField("car_year", "Año", input("year", { type: "number", min: "1800", max: "2100", step: "1" }), "Año del modelo."),
        guidedField("car_author", "Autor", input("author", { maxlength: "80" }), "Quién figura como creador del coche."),
        guidedField("car_tags", "Etiquetas", el("input", { name: "car_tags", value: (s.tags || []).join(", "), placeholder: (l.tags || []).join(", ") }), "Palabras para buscar el coche, separadas por comas (por ejemplo: turbo, deportivo)."),
        coverBox, logoBox);
      checkId();
      stepData.body = () => ({
        project: pid, ...image,
        ...Object.fromEntries(["name", "description", "class", "brand", "country", "year", "author", "tags"].map((n) => [n, form.elements[`car_${n}`].value])),
      });
      if (!info.cover && !COVER_CACHE[pid]) {  // la portada automática tarda: llega cuando esté, sin bloquear
        (PREVIEW_BUSY[pid] ||= api(`/api/details_preview?project=${encodeURIComponent(pid)}`).finally(() => { delete PREVIEW_BUSY[pid]; }))
          .then((r) => { COVER_CACHE[pid] = r.cover; if (!image.cover) { cover.img.src = r.cover; cover.img.hidden = false; } }).catch(() => {});
      }
    },
    async save() {
      if (!stepData.body) return true;
      if (!valid(stepData.panel)) return false;
      await api("/api/details", stepData.body());
      const mass = form.elements.driver_mass.value;
      if (Number(mass) !== Number(DETAIL.driver_mass_kg)) {
        await api("/api/driver_mass", { project: pid, driver_mass: mass });
        DETAIL.driver_mass_kg = Number(mass);
      }
      return true;
    },
    async leave(dir) {
      if (!stepData.body) return dir < 0;
      if (dir > 0) return stepData.save();
      // volver nunca se bloquea: lo escrito sigue en la pantalla y «Siguiente» lo guarda
      if ([...stepData.panel.querySelectorAll("input")].every((i) => i.checkValidity())) await stepData.save().catch(() => {});
      return true;
    },
  };

  // extras: se reutiliza el bloque del Pipeline y se reparte una sección por pantalla
  let extras = null;
  const extraSection = (i) => {
    if (!extras) {
      const fs = extrasBlock();
      extras = [...fs.querySelectorAll("details.xsec")];
    }
    const d = extras[i];
    d.open = true;
    d.querySelector("summary").hidden = true;
    return d;
  };
  // orden de extrasBlock(): 0 volante (ya preguntado), 1 luces, 2 neumáticos, 3 llamas y 3D, 4 ayudas
  const extra = (index, id, name, heading, text) => ({
    id, name, title: heading, lead: text,
    enter(p) { if (!p.childElementCount) p.append(el("div", { class: "extras" }, extraSection(index))); },
    async leave(dir) { return dir < 0 || valid(this.panel); },
  });
  const extraSteps = [
    extra(1, "lights", "Luces", "Luces", "Se detectan solas. Solo tienes que entrar si quieres revisarlas. Si no, pulsa «Siguiente»."),
    extra(2, "tyres", "Neumáticos", "Neumáticos extra", "Opcional: añade neumáticos del Assetto Corsa original además del convertido."),
    extra(3, "flames", "Llamas y detalles 3D", "Llamas del escape y detalles 3D", "Opcional. Las opciones ya marcadas son las recomendadas."),
    extra(4, "aids", "Ayudas de conducción", "Ayudas de conducción", "Opcional: lo que marques se podrá ajustar en los boxes del juego."),
  ];

  const stepFinish = {
    id: "finish", name: "Crear e instalar", title: "Todo listo",
    lead: "Revisa el resumen. Al pulsar el botón se crea un intento nuevo y se copia el coche a tu Assetto Corsa.",
    enter(p) {
      const v = (n) => (form.elements[n] ? form.elements[n].value.trim() : "");
      const checked = (n) => !!(form.elements[n] && form.elements[n].checked);
      const aids = [["x_abs", "ABS"], ["x_tc", "Control de tracción"], ["x_bias", "Reparto de frenada"], ["x_shifter", "Palanca de cambios"], ["x_turbo", "Turbo ajustable"]].filter(([n]) => checked(n)).map(([, t]) => t);
      const rows = [
        ["Volante", G.wheel ? "Sí" : "No (si el conversor detecta uno, se incluye)"], ["Nombre", v("car_name") || "automático"], ["Identificador (Car ID)", fullCarId(v("car_id"))],
        ["Peso del piloto (kg)", v("driver_mass")], ["Neumáticos extra", String(form.querySelectorAll("input[name=compound]:checked").length)],
        ["Llamas del escape", checked("x_backfire") ? "Sí" : "No"], ["Ayudas de conducción", aids.join(", ") || "ninguna"],
      ];
      if (!form.elements.best_effort) p.append(bestEffortField(DETAIL.best_effort));
      const result = el("div", {}), installed = el("div", { "aria-live": "polite" });
      api(`/api/car_id?car_id=${encodeURIComponent(fullCarId(v("car_id")))}`).then((r) => {
        if (r.installed_at) installed.replaceChildren(el("div", { class: "notice warning" }, "Ya hay un coche instalado con este identificador: al instalar se sustituirá (el anterior se guarda en la papelera de beam2ac)."));
      }).catch(() => {});
      p.replaceChildren(el("dl", { class: "g-summary" }, rows.flatMap(([k, x]) => [el("dt", {}, k), el("dd", {}, x)])),
        installed,
        el("p", { class: "muted" }, "El coche usa el piloto del juego original: es solo para tu equipo, no se puede compartir ni publicar."), result);
      stepFinish.result = result; G.finished = false;
      next.textContent = "Crear intento nuevo e instalar en Assetto Corsa";
    },
    async leave(dir) {
      if (dir < 0) return true;
      if (!confirm(`Se creará un intento nuevo y el coche se copiará a tu Assetto Corsa como «${fullCarId(form.elements.car_id.value.trim())}». Si ya hay un coche con ese identificador, se sustituirá (el anterior se guarda en la papelera de beam2ac). ¿Continuar?`)) return false;
      const result = stepFinish.result, list = guidedStages(), cancel = cancelButton();
      result.replaceChildren(el("h3", {}, "Creando el coche…"), list,
        el("p", { class: "muted" }, "Cuando todas las etapas terminen, se empaqueta y se instala el coche. Puede tardar un poco más."), el("div", { class: "actions" }, cancel));
      result.scrollIntoView({ block: "start" });
      form.elements.confirm.checked = true; form.elements.install_overwrite.checked = true;
      const r = await runJob("export", form, list);
      const x = r.result;
      let approx = null;
      if (x && x.attempt) { try { approx = approxView((await api(`/api/export?project=${encodeURIComponent(pid)}&attempt=${x.attempt}`)).approximations); } catch (e) { /* sin explicación */ } }
      if (r.status === "hecha" && x && x.installed_to) {
        G.finished = true; back.hidden = next.hidden = true;
        result.replaceChildren(el("div", { class: "notice ok" }, el("strong", {}, "¡Coche instalado en Assetto Corsa!"),
          el("p", {}, "Abre el juego y búscalo en la lista de coches. Todavía no está probado: condúcelo para comprobar que va bien."),
          el("p", { class: "small" }, el("code", {}, x.installed_to))), approx,
          el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: close }, "Terminar")));
        return false;
      }
      const blocked = x && x.verdict === "bloqueado";
      result.replaceChildren(...[failure(blocked ? "El coche no se ha instalado: se han encontrado errores que lo impiden." : (r.status === "cancelada" ? "Se ha cancelado." : "No se ha podido crear o instalar el coche."), r.error),
        blocked ? el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: async () => { await close(); setSimple(false); selectTab("resultados"); showAttempt(x.attempt); } }, "Ver los errores")) : null, approx].filter(Boolean));
      return false;
    },
  };

  const steps = [stepPrepare, stepWheel, stepCameras, stepHands, stepData, ...extraSteps, stepFinish];
  for (const s of steps) { s.panel = el("section", { class: "g-panel", hidden: true }); body.append(s.panel); }
  // los envía startExport desde el mismo formulario; solo se marcan al confirmar el último paso
  body.append(el("input", { type: "checkbox", name: "confirm", hidden: true }), el("input", { type: "checkbox", name: "install_overwrite", hidden: true }));

  function valid(panel) {
    const bad = [...panel.querySelectorAll("input, select, textarea")].find((i) => !i.checkValidity());
    if (!bad) return true;
    for (let d = bad.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
    bad.reportValidity(); say("Revisa el campo marcado.");
    return false;
  }
  const visible = () => steps.filter((s) => !s.when || s.when());
  function renderRail() {
    const list = visible(), now = steps[G.index];
    rail.replaceChildren(...list.map((s, i) => el("li", { class: s === now ? "now" : (i < list.indexOf(now) ? "done" : ""), "aria-current": s === now ? "step" : undefined },
      el("span", { class: "g-num", "aria-hidden": "true" }, i < list.indexOf(now) ? "✓" : String(i + 1)), el("span", {}, s.name), i < list.indexOf(now) ? el("span", { class: "sr-only" }, "(hecho)") : null)));
  }
  function show(step) {
    G.index = steps.indexOf(step);
    for (const s of steps) s.panel.hidden = s !== step;
    title.textContent = step.title; lead.textContent = step.lead; say("");
    dlg.classList.toggle("wide", !!step.wide);
    back.hidden = step === steps[0]; adv.hidden = step !== steps[0]; next.hidden = false; next.textContent = "Siguiente";
    renderRail(); title.focus();
    Promise.resolve(step.enter(step.panel)).catch((e) => say(e.message));
  }
  async function move(dir) {
    if (G.busy) return;
    const step = steps[G.index];
    setBusy(true);
    let ok = false;
    try { ok = step.leave ? await step.leave(dir) : true; }
    catch (e) { say(e.message); }
    setBusy(false);
    if (!ok || !G.alive) { if (G.alive && step === stepWheel) title.textContent = step.title; return; }
    const list = visible();
    const to = list[list.indexOf(step) + dir];
    if (to) show(to);
  }
  G.rebuild = async () => {  // el editor de cámaras pide regenerar un modelo sin volante: antes guarda
    if (G.busy) return;
    let ok = false;
    setBusy(true);
    try { ok = await steps[G.index].leave(-1); } catch (e) { say(e.message); }
    setBusy(false);
    if (!ok || !G.alive) return;
    G.wheel = null;  // se vuelve a preguntar
    show(stepWheel);
  };

  document.body.append(dlg); dlg.showModal();
  show(stepPrepare);
}
$("btn-guided").addEventListener("click", openGuided);
