"use strict";
// Interfaz de la app de correos. Todo el contenido del usuario se pinta con
// textContent / nodos de texto: nunca con innerHTML, para evitar inyección.

(() => {
  // ---------- token de sesión (llega en #t=… y no se envía en la URL) ----------
  const hash = new URLSearchParams(location.hash.slice(1));
  if (hash.get("t")) {
    sessionStorage.setItem("token", hash.get("t"));
    history.replaceState(null, "", location.pathname);
  }
  const TOKEN = sessionStorage.getItem("token") || "";

  const $ = (sel) => document.querySelector(sel);
  const estado = { correos: [], categorias: [], q: "", categoria: "", correo: "", archivados: false };
  let ultimaPeticion = 0;

  // ---------- utilidades ----------
  function el(tag, props = {}, ...hijos) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const h of hijos.flat()) if (h !== null && h !== undefined && h !== false) n.append(h);
    return n;
  }

  async function api(metodo, ruta, cuerpo) {
    let r;
    try {
      r = await fetch("/api/" + ruta, {
        method: metodo,
        headers: { "X-Token": TOKEN, "Content-Type": "application/json" },
        body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      });
    } catch {
      throw new Error("No hay conexión con la app. ¿Has cerrado la ventana negra? Vuelve a abrir ABRIR-CORREOS.cmd.");
    }
    let datos = {};
    try { datos = await r.json(); } catch { /* respuesta vacía */ }
    if (!r.ok) throw new Error(datos.error || `Error ${r.status}`);
    return datos;
  }

  let temporizadorAviso;
  function avisar(texto, mal = false) {
    const a = $("#aviso");
    a.textContent = texto;
    a.classList.toggle("mal", mal);
    a.hidden = false;
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => (a.hidden = true), mal ? 6000 : 3000);
  }

  function confirmar(titulo, texto, textoSi = "Aceptar") {
    const d = $("#dlg-confirmar");
    $("#t-confirmar").textContent = titulo;
    $("#txt-confirmar").textContent = texto;
    $("#conf-si").textContent = textoSi;
    d.showModal();
    return new Promise((ok) => {
      const fin = (v) => { d.close(); $("#conf-si").onclick = $("#conf-no").onclick = d.oncancel = null; ok(v); };
      $("#conf-si").onclick = () => fin(true);
      $("#conf-no").onclick = () => fin(false);
      d.oncancel = () => fin(false);
    });
  }

  const quitarTildes = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  // Devuelve un fragmento con las palabras buscadas marcadas con <mark>.
  function resaltar(texto, tokens) {
    const frag = document.createDocumentFragment();
    texto = texto || "";
    if (!tokens.length) { frag.append(texto); return frag; }
    let norm = "";
    const mapa = [];
    for (let i = 0; i < texto.length; i++) {
      const n = quitarTildes(texto[i]);
      for (let j = 0; j < n.length; j++) { norm += n[j]; mapa.push(i); }
    }
    const marcas = new Array(texto.length).fill(false);
    for (const t of tokens) {
      let p = norm.indexOf(t);
      while (p !== -1) {
        for (let k = p; k < p + t.length; k++) marcas[mapa[k]] = true;
        p = norm.indexOf(t, p + t.length);
      }
    }
    let i = 0;
    while (i < texto.length) {
      let j = i;
      while (j < texto.length && marcas[j] === marcas[i]) j++;
      const trozo = texto.slice(i, j);
      frag.append(marcas[i] ? el("mark", { text: trozo }) : trozo);
      i = j;
    }
    return frag;
  }

  const plural = (n, una, varias) => `${n} ${n === 1 ? una : varias}`;
  const tokensActuales = () => quitarTildes(estado.q).split(/\s+/).filter(Boolean);
  const correoPorId = (id) => estado.correos.find((c) => c.id === id);

  // ---------- carga ----------
  async function cargarEstado() {
    const d = await api("GET", "estado");
    estado.correos = d.correos;
    estado.categorias = d.categorias;
    $("#ruta-db").textContent = d.ruta_db;
    if (estado.correo && !correoPorId(Number(estado.correo))) estado.correo = "";
    pintarCorreos();
    pintarFiltros();
  }

  async function refrescar() {
    try {
      $("#error-carga").hidden = true;
      await cargarEstado();
      await buscar();
    } catch (e) {
      mostrarErrorCarga(e.message);
    }
  }

  function mostrarErrorCarga(msg) {
    const e = $("#error-carga");
    e.textContent = msg;
    e.hidden = false;
  }

  async function buscar() {
    const id = ++ultimaPeticion;
    const p = new URLSearchParams({ q: estado.q, categoria: estado.categoria, correo: estado.correo,
      archivados: estado.archivados ? "1" : "0" });
    try {
      const d = await api("GET", "buscar?" + p.toString());
      if (id !== ultimaPeticion) return; // llegó una respuesta más nueva
      $("#error-carga").hidden = true;
      pintarResultados(d);
    } catch (e) {
      if (id === ultimaPeticion) mostrarErrorCarga(e.message);
    }
  }

  // ---------- pintar ----------
  function correosVisibles() {
    return estado.correos.filter((c) => estado.archivados || c.estado === "activo" || String(c.id) === estado.correo);
  }

  function pintarCorreos() {
    const lista = $("#lista-correos");
    lista.replaceChildren();
    const visibles = correosVisibles();
    const activos = estado.correos.filter((c) => c.estado === "activo").length;
    $("#n-correos").textContent = estado.correos.length ? `${activos} activo${activos === 1 ? "" : "s"}` : "";
    $("#vacio-correos").hidden = estado.correos.length > 0;
    if (estado.correos.length && !visibles.length) {
      lista.append(el("li", { class: "vacio", text: "Todos tus correos están archivados. Marca «Ver archivados»." }));
    }
    for (const c of visibles) {
      const sel = String(c.id) === estado.correo;
      lista.append(el("li", {
        class: `item-correo${sel ? " activo" : ""}${c.estado === "archivado" ? " archivado" : ""}`,
        tabindex: "0", role: "button", "aria-pressed": sel ? "true" : "false",
        onclick: () => seleccionarCorreo(sel ? "" : String(c.id)),
        onkeydown: (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); seleccionarCorreo(sel ? "" : String(c.id)); } },
      },
        el("div", { class: "alias", text: c.alias }),
        el("div", { class: "dir", text: c.direccion }),
        el("div", { class: "meta", text: [c.proveedor, `${c.num_cuentas} cuenta${c.num_cuentas === 1 ? "" : "s"}`,
          c.estado === "archivado" ? "archivado" : ""].filter(Boolean).join(" · ") }),
      ));
    }
  }

  function pintarFiltros() {
    const fc = $("#f-categoria");
    fc.replaceChildren(el("option", { value: "", text: "Todas" }),
      ...estado.categorias.map((c) => el("option", { value: c, text: c })));
    if (estado.categoria && !estado.categorias.includes(estado.categoria)) estado.categoria = "";
    fc.value = estado.categoria;
    const fo = $("#f-correo");
    fo.replaceChildren(el("option", { value: "", text: "Todos" }),
      ...correosVisibles().map((c) => el("option", { value: String(c.id), text: `${c.alias} — ${c.direccion}` })));
    fo.value = estado.correo;
    $("#dl-categorias").replaceChildren(
      ...[...new Set([...estado.categorias, "Juegos", "Redes sociales", "Compras", "Streaming", "Estudios", "Trabajo", "Finanzas", "Otros"])]
        .map((c) => el("option", { value: c })));
  }

  function pintarFichaCorreo() {
    const caja = $("#cabecera-correo");
    const c = correoPorId(Number(estado.correo));
    if (!c) { caja.hidden = true; caja.replaceChildren(); return; }
    caja.hidden = false;
    caja.replaceChildren(
      el("p", { class: "etq", text: "Correo abierto" + (c.estado === "archivado" ? " · archivado" : "") }),
      el("h3", { text: c.alias }),
      el("div", { class: "dir", text: c.direccion }),
      c.proveedor ? el("div", { class: "etq", text: c.proveedor }) : null,
      c.notas ? el("p", { class: "notas", text: c.notas }) : null,
      el("div", { class: "botones" },
        el("button", { type: "button", class: "btn btn-mini btn-primario", text: "+ Cuenta en este correo",
          onclick: () => abrirCuenta(null, c.id) }),
        el("button", { type: "button", class: "btn btn-mini", text: "Editar correo", onclick: () => abrirCorreo(c) }),
        el("button", { type: "button", class: "btn btn-mini", text: c.estado === "activo" ? "Archivar" : "Restaurar",
          onclick: () => archivar(c) }),
        el("button", { type: "button", class: "btn btn-mini btn-tenue", text: "Cerrar", onclick: () => seleccionarCorreo("") }),
      ),
    );
  }

  function tarjetaCuenta(cu, tokens) {
    return el("li", {
      class: "tarjeta", tabindex: "0", role: "button", "aria-label": `Abrir ${cu.servicio}`,
      onclick: () => abrirCuenta(cu.id),
      onkeydown: (ev) => { if (ev.key === "Enter") abrirCuenta(cu.id); },
    },
      el("div", { class: "fila-sup" },
        el("span", { class: "servicio" }, resaltar(cu.servicio, tokens)),
        cu.categoria ? el("span", { class: "tag" }, resaltar(cu.categoria, tokens)) : null,
        cu.aproximada ? el("span", { class: "tag aprox", text: "coincidencia aproximada" }) : null,
      ),
      cu.usuario ? el("div", { class: "usuario" }, resaltar(cu.usuario, tokens)) : null,
      cu.nombre_visible ? el("div", { class: "visible" }, "Nombre visible: ", resaltar(cu.nombre_visible, tokens)) : null,
      cu.notas ? el("p", { class: "notas" }, resaltar(cu.notas, tokens)) : null,
      cu.fecha ? el("div", { class: "fecha", text: "Fecha: " + cu.fecha }) : null,
      el("div", { class: "chips" },
        cu.correos.length ? cu.correos.map((c) => el("button", {
          type: "button", class: `chip${c.estado === "archivado" ? " arch" : ""}`,
          title: `Abrir ${c.alias}`,
          onclick: (ev) => { ev.stopPropagation(); if (c.estado === "archivado") setArchivados(true); seleccionarCorreo(String(c.id)); },
        }, resaltar(`${c.alias} · ${c.direccion}`, tokens))) : el("span", { class: "tag", text: "sin correo vinculado" }),
      ),
    );
  }

  function pintarResultados(d) {
    pintarFichaCorreo();
    const tokens = tokensActuales();
    const c = correoPorId(Number(estado.correo));
    let titulo = c ? `Cuentas vinculadas a ${c.alias}` : "Todas las cuentas";
    if (estado.q.trim()) titulo = `Resultados para «${estado.q.trim()}»` + (c ? ` en ${c.alias}` : "");
    if (estado.categoria) titulo += ` · ${estado.categoria}`;
    $("#t-resultados").textContent = `${titulo} (${d.cuentas.length})`;

    const lc = $("#lista-correos-encontrados");
    lc.replaceChildren(...d.correos.map((co) => el("li", {
      tabindex: "0", role: "button", onclick: () => seleccionarCorreo(String(co.id)),
      onkeydown: (ev) => { if (ev.key === "Enter") seleccionarCorreo(String(co.id)); },
    }, el("span", { class: "etq", text: "Correo · " }), resaltar(co.alias, tokens), " — ",
      el("span", { class: "cian" }, resaltar(co.direccion, tokens)),
      co.notas ? el("span", { class: "visible" }, " · ", resaltar(co.notas, tokens)) : null)));
    lc.hidden = d.correos.length === 0;

    $("#lista-cuentas").replaceChildren(...d.cuentas.map((cu) => tarjetaCuenta(cu, tokens)));

    const vacio = $("#vacio-cuentas");
    vacio.replaceChildren();
    if (d.cuentas.length) { vacio.hidden = true; return; }
    vacio.hidden = false;
    if (!estado.correos.length) {
      vacio.append(el("p", { text: "Primero añade un correo con «+ Correo»; después podrás vincularle cuentas con «+ Cuenta»." }));
    } else if (estado.q.trim() || estado.categoria) {
      if (!d.correos.length) vacio.append(el("p", { text: "No hay coincidencias." }));
      vacio.append(el("p", { text: "Prueba con menos palabras, revisa la ortografía o quita los filtros de categoría/correo." }));
    } else if (c) {
      vacio.append(el("p", { text: "Este correo aún no tiene cuentas vinculadas." }),
        el("p", { text: "Pulsa «+ Cuenta en este correo» para añadir una." }));
    } else {
      vacio.append(el("p", { text: "Todavía no hay cuentas. Pulsa «+ Cuenta» para añadir la primera (por ejemplo, Valorant con tu Riot ID)." }));
    }
  }

  // ---------- acciones de filtro ----------
  function seleccionarCorreo(id) {
    estado.correo = id;
    pintarCorreos();
    pintarFiltros();
    buscar();
  }

  function setArchivados(v) {
    estado.archivados = v;
    $("#f-archivados").checked = v;
    pintarCorreos();
    pintarFiltros();
  }

  let temporizadorBusqueda;
  $("#q").addEventListener("input", (ev) => {
    estado.q = ev.target.value;
    clearTimeout(temporizadorBusqueda);
    temporizadorBusqueda = setTimeout(buscar, 150);
  });
  $("#q").addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") { ev.target.value = ""; estado.q = ""; buscar(); }
  });
  $("#f-categoria").addEventListener("change", (ev) => { estado.categoria = ev.target.value; buscar(); });
  $("#f-correo").addEventListener("change", (ev) => seleccionarCorreo(ev.target.value));
  $("#f-archivados").addEventListener("change", (ev) => {
    setArchivados(ev.target.checked);
    const c = correoPorId(Number(estado.correo));
    if (!ev.target.checked && c && c.estado === "archivado") estado.correo = "";
    pintarCorreos(); pintarFiltros(); buscar();
  });

  // ---------- diálogos ----------
  document.querySelectorAll("[data-cerrar]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

  function errorDialogo(dlg, msg) {
    const e = dlg.querySelector("[data-error]");
    e.textContent = msg || "";
    e.hidden = !msg;
  }

  const PARECE_SECRETO = /contrase[ñn]a|password|passwd|\bpass\s*[:=]|\bpin\s*[:=]|c[oó]digo\s+de\s+(verificaci|recuperaci|respaldo)|backup\s*code/i;
  async function avisoSecretos(texto) {
    if (!PARECE_SECRETO.test(texto)) return true;
    return confirmar("¿Contiene una contraseña o código?",
      "Parece que las notas mencionan una contraseña o un código. Esta app no está pensada para guardarlos " +
      "(no están cifrados). Te recomiendo quitarlos. ¿Guardar igualmente?", "Guardar igualmente");
  }

  // Correo
  let correoEditando = null;
  function abrirCorreo(c = null) {
    correoEditando = c;
    const f = $("#form-correo");
    f.reset();
    $("#t-dlg-correo").textContent = c ? "Editar correo" : "Nuevo correo";
    if (c) for (const k of ["alias", "direccion", "proveedor", "notas", "estado"]) f.elements[k].value = c[k] || "";
    else f.elements.alias.value = `Correo ${estado.correos.length + 1}`;
    errorDialogo($("#dlg-correo"));
    $("#dlg-correo").showModal();
    f.elements[c ? "alias" : "direccion"].focus();
  }

  $("#form-correo").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = ev.target;
    const datos = Object.fromEntries(["alias", "direccion", "proveedor", "notas", "estado"].map((k) => [k, f.elements[k].value]));
    if (!datos.alias.trim() || !datos.direccion.trim()) return errorDialogo($("#dlg-correo"), "Rellena el alias y la dirección.");
    if (!(await avisoSecretos(datos.notas))) return;
    try {
      const r = correoEditando ? await api("PUT", `correos/${correoEditando.id}`, datos) : await api("POST", "correos", datos);
      $("#dlg-correo").close();
      avisar(correoEditando ? "Correo actualizado." : "Correo añadido.");
      if (!correoEditando) estado.correo = String(r.id);
      if (r.estado === "archivado") setArchivados(true);
      await refrescar();
    } catch (e) { errorDialogo($("#dlg-correo"), e.message); }
  });

  async function archivar(c) {
    const nuevo = c.estado === "activo" ? "archivado" : "activo";
    if (nuevo === "archivado" && !(await confirmar("Archivar correo",
      `«${c.alias}» dejará de aparecer en la lista y en la búsqueda (sus cuentas se conservan). Podrás restaurarlo marcando «Ver archivados».`, "Archivar"))) return;
    try {
      await api("POST", `correos/${c.id}/estado`, { estado: nuevo });
      avisar(nuevo === "archivado" ? "Correo archivado." : "Correo restaurado.");
      if (nuevo === "archivado" && !estado.archivados) estado.correo = "";
      await refrescar();
    } catch (e) { avisar(e.message, true); }
  }

  // Cuenta
  let cuentaEditando = null;
  async function abrirCuenta(id = null, correoPreseleccionado = null) {
    if (!estado.correos.length) return avisar("Primero añade un correo con «+ Correo».", true);
    let cu = null;
    if (id) {
      try { cu = await api("GET", `cuentas/${id}`); } catch (e) { return avisar(e.message, true); }
    }
    cuentaEditando = cu;
    const f = $("#form-cuenta");
    f.reset();
    $("#t-dlg-cuenta").textContent = cu ? "Cuenta · " + cu.servicio : "Nueva cuenta";
    $("#btn-borrar-cuenta").hidden = !cu;
    if (cu) for (const k of ["servicio", "usuario", "nombre_visible", "categoria", "fecha", "notas"]) f.elements[k].value = cu[k] || "";
    const marcados = new Set(cu ? cu.correos.map((c) => c.id)
      : [correoPreseleccionado || Number(estado.correo) || (estado.correos.length === 1 ? estado.correos[0].id : 0)]);
    const opciones = estado.correos.filter((c) => c.estado === "activo" || marcados.has(c.id));
    $("#cuenta-correos").replaceChildren(...opciones.map((c) => el("label", { class: "check" },
      el("input", { type: "checkbox", value: String(c.id), checked: marcados.has(c.id) }),
      el("span", { text: c.alias + " " }), el("span", { class: "dir", text: c.direccion }),
      c.estado === "archivado" ? el("span", { class: "tag", text: "archivado" }) : null)));
    errorDialogo($("#dlg-cuenta"));
    $("#dlg-cuenta").showModal();
    f.elements.servicio.focus();
  }

  $("#form-cuenta").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = ev.target;
    const datos = Object.fromEntries(["servicio", "usuario", "nombre_visible", "categoria", "fecha", "notas"].map((k) => [k, f.elements[k].value]));
    datos.correos = [...document.querySelectorAll("#cuenta-correos input:checked")].map((i) => Number(i.value));
    if (!datos.servicio.trim()) return errorDialogo($("#dlg-cuenta"), "Indica el servicio o la plataforma.");
    if (!datos.correos.length) return errorDialogo($("#dlg-cuenta"), "Marca al menos un correo asociado.");
    if (!(await avisoSecretos(datos.notas + " " + datos.nombre_visible))) return;
    try {
      if (cuentaEditando) await api("PUT", `cuentas/${cuentaEditando.id}`, datos);
      else await api("POST", "cuentas", datos);
      $("#dlg-cuenta").close();
      avisar(cuentaEditando ? "Cuenta actualizada." : "Cuenta añadida.");
      await refrescar();
    } catch (e) { errorDialogo($("#dlg-cuenta"), e.message); }
  });

  $("#btn-borrar-cuenta").addEventListener("click", async () => {
    const cu = cuentaEditando;
    if (!cu) return;
    $("#dlg-cuenta").close();
    if (!(await confirmar("Eliminar cuenta", `Se eliminará el registro de ${cu.servicio}${cu.usuario ? " (" + cu.usuario + ")" : ""}. No se puede deshacer.`, "Eliminar"))) return;
    try {
      await api("DELETE", `cuentas/${cu.id}`);
      avisar("Cuenta eliminada.");
      await refrescar();
    } catch (e) { avisar(e.message, true); }
  });

  $("#btn-nuevo-correo").addEventListener("click", () => abrirCorreo());
  $("#btn-nueva-cuenta").addEventListener("click", () => abrirCuenta());

  // ---------- datos: copia, exportar, importar, borrar ----------
  const dlgDatos = $("#dlg-datos");
  $("#btn-datos").addEventListener("click", () => {
    errorDialogo(dlgDatos);
    $("#confirma-borrar").value = "";
    $("#btn-borrar-todo").disabled = true;
    dlgDatos.showModal();
  });

  $("#btn-copia").addEventListener("click", async () => {
    try {
      const r = await api("POST", "copia");
      errorDialogo(dlgDatos);
      avisar("Copia creada en: " + r.ruta);
    } catch (e) { errorDialogo(dlgDatos, e.message); }
  });

  $("#btn-exportar").addEventListener("click", async () => {
    dlgDatos.close();
    const ok = await confirmar("Exportar datos",
      "El archivo contendrá tus correos, usuarios y notas en texto legible. Guárdalo en un sitio seguro y no lo compartas.", "Exportar");
    dlgDatos.showModal();
    if (!ok) return;
    try {
      const d = await api("GET", "exportar");
      const blob = new Blob([JSON.stringify(d, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = el("a", { href: url, download: `correos-export-${new Date().toISOString().slice(0, 10)}.json` });
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      avisar(`Exportado: ${plural(d.correos.length, "correo", "correos")} y ${plural(d.cuentas.length, "cuenta", "cuentas")} (mira tu carpeta de Descargas).`);
    } catch (e) { errorDialogo(dlgDatos, e.message); }
  });

  $("#btn-importar").addEventListener("click", async () => {
    const archivo = $("#archivo-importar").files[0];
    if (!archivo) return errorDialogo(dlgDatos, "Elige primero un archivo .json exportado desde esta app.");
    let contenido;
    try { contenido = JSON.parse(await archivo.text()); } catch {
      return errorDialogo(dlgDatos, "El archivo no es un JSON válido.");
    }
    const modo = document.querySelector("input[name=modo-imp]:checked").value;
    dlgDatos.close();
    const ok = await confirmar(modo === "reemplazar" ? "Reemplazar todo" : "Importar datos",
      modo === "reemplazar"
        ? "Se BORRARÁN todos tus datos actuales y se sustituirán por los del archivo. Te recomiendo crear antes una copia de seguridad."
        : "Se añadirán los correos y cuentas del archivo. Los que ya existan se omitirán.",
      modo === "reemplazar" ? "Reemplazar" : "Importar");
    dlgDatos.showModal();
    if (!ok) return;
    try {
      const r = await api("POST", "importar", { modo, datos: contenido });
      errorDialogo(dlgDatos);
      $("#archivo-importar").value = "";
      avisar(`Importado: ${plural(r.correos_nuevos, "correo nuevo", "correos nuevos")} y ${plural(r.cuentas_nuevas, "cuenta nueva", "cuentas nuevas")}` +
        (r.correos_omitidos || r.cuentas_omitidas ? ` (omitidos por repetidos: ${r.correos_omitidos} correos, ${r.cuentas_omitidas} cuentas).` : "."));
      await refrescar();
    } catch (e) { errorDialogo(dlgDatos, e.message); }
  });

  $("#confirma-borrar").addEventListener("input", (ev) => {
    $("#btn-borrar-todo").disabled = ev.target.value.trim() !== "BORRAR TODO";
  });
  $("#btn-borrar-todo").addEventListener("click", async () => {
    try {
      await api("POST", "borrar-todo", { confirmacion: $("#confirma-borrar").value.trim() });
      dlgDatos.close();
      estado.correo = ""; estado.categoria = "";
      avisar("Se han borrado todos los datos.");
      await refrescar();
    } catch (e) { errorDialogo(dlgDatos, e.message); }
  });

  $("#btn-apagar").addEventListener("click", async () => {
    if (!(await confirmar("Cerrar app", "Se detendrá la app local. Para volver a usarla, abre ABRIR-CORREOS.cmd.", "Cerrar app"))) return;
    try { await api("POST", "apagar"); } catch { /* ya estaba cerrada */ }
    document.body.replaceChildren(el("div", { class: "vacio", text: "App cerrada. Ya puedes cerrar esta pestaña." }));
  });

  // ---------- arranque ----------
  if (!TOKEN) {
    mostrarErrorCarga("Abre la app con ABRIR-CORREOS.cmd: esta pestaña no tiene acceso.");
  } else {
    refrescar();
    $("#q").focus();
  }
})();
