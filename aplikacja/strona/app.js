"use strict";
// Strona Kalkulatora typów. Bez zewnętrznych bibliotek: działa także bez internetu.

const widok = document.getElementById("widok");
const stanStrony = { liga: "", dni: 7, grupa: "", okres: "", szukaj: "" };
let licznikWidokow = 0;

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const proc = (p, miejsc = 1) => p == null ? "?" : (p * 100).toFixed(miejsc).replace(".", ",") + "%";
const liczba = (x, miejsc = 1) => x == null ? "?" : Number(x).toFixed(miejsc).replace(".", ",");
const zeZnakiem = (x, miejsc = 1) => (x > 0 ? "+" : "") + liczba(x, miejsc);
const naLiczbe = s => { const x = parseFloat(String(s).replace(",", ".").trim()); return Number.isFinite(x) ? x : null; };

async function api(sciezka, dane) {
  const odp = await fetch(sciezka, dane === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dane) });
  let j = null;
  try { j = await odp.json(); } catch (e) { /* brak treści */ }
  if (!odp.ok) throw new Error((j && (j.blad || j.detail && JSON.stringify(j.detail))) || `Błąd serwera (${odp.status})`);
  return j;
}

function pokazBlad(e) {
  const brakSerwera = e instanceof TypeError;
  widok.innerHTML = `<div class="blad">${esc(brakSerwera ? "Nie mogę połączyć się z aplikacją na komputerze. Sprawdź, czy jest uruchomiona (skrypty\\start.ps1)." : e.message)}</div>
    <p><a href="#/">Wróć do listy meczów</a></p>`;
}

// ---------- daty ----------
const dzienLokalny = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
function opisDnia(iso) {
  const dzis = new Date(), jutro = new Date(Date.now() + 864e5);
  const d = new Date(iso + "T12:00:00");
  const nazwa = d.toLocaleDateString("pl-PL", { weekday: "long", day: "numeric", month: "long" });
  if (iso === dzienLokalny(dzis)) return "Dziś, " + nazwa;
  if (iso === dzienLokalny(jutro)) return "Jutro, " + nazwa;
  return nazwa.charAt(0).toUpperCase() + nazwa.slice(1);
}
const godzina = utc => utc ? new Date(utc).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" }) : "";
const krotko = utc => utc ? new Date(utc).toLocaleString("pl-PL", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
const dataCzas = utc => utc ? new Date(utc).toLocaleString("pl-PL", { day: "numeric", month: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "brak";

// ---------- pasek świeżości danych ----------
async function odswiezPasek() {
  const el = document.getElementById("swiezosc");
  try {
    const s = await api("/api/stan");
    if (!s.ostatnie_pobranie) { el.textContent = "Baza jest pusta. Pobierz dane w zakładce Dane."; el.className = "swiezosc stare"; return s; }
    const godzin = (Date.now() - new Date(s.ostatnie_pobranie)) / 36e5;
    el.className = "swiezosc" + (godzin > 36 ? " stare" : "");
    el.textContent = `Dane pobrane: ${dataCzas(s.ostatnie_pobranie)}` + (godzin > 36 ? ` (${Math.floor(godzin / 24)} dni temu, liczę na tym, co jest)` : "") +
      (s.odswiezanie.w_toku ? " · trwa odświeżanie…" : "");
    return s;
  } catch (e) { el.textContent = ""; return null; }
}

// ---------- lista meczów ----------
async function widokMecze(nr) {
  const { mecze } = await api(`/api/mecze?dni=${stanStrony.dni}`);
  if (nr !== licznikWidokow) return;
  const ligi = [...new Set(mecze.map(m => m.liga))].sort();
  if (stanStrony.liga && !ligi.includes(stanStrony.liga)) stanStrony.liga = "";
  const wybrane = mecze.filter(m => !stanStrony.liga || m.liga === stanStrony.liga);
  const dni = new Map();
  for (const m of wybrane) {
    const d = m.start_utc ? dzienLokalny(new Date(m.start_utc)) : m.data;
    if (!dni.has(d)) dni.set(d, []);
    dni.get(d).push(m);
  }
  let h = `<div class="zetony"><button class="zeton ${stanStrony.liga ? "" : "tu"}" data-liga="">Wszystkie</button>` +
    ligi.map(l => `<button class="zeton ${stanStrony.liga === l ? "tu" : ""}" data-liga="${esc(l)}">${esc(l)}</button>`).join("") + `</div>`;
  if (!wybrane.length) h += `<p class="cicho">Brak meczów w terminarzu na najbliższe ${stanStrony.dni} dni. Odśwież dane w zakładce Dane albo policz mecz w zakładce Własny mecz.</p>`;
  for (const [d, lista] of [...dni.entries()].sort()) {
    h += `<div class="dzien">${esc(opisDnia(d))}</div><div class="lista">` + lista.map(m => {
      const q = new URLSearchParams({ liga: m.liga, gosp: m.gospodarz, gosc: m.gosc, data: m.data });
      if (m.neutralny) q.set("neutralny", "1");
      return `<a class="pozycja" href="#/mecz?${q}"><span class="godz">${esc(godzina(m.start_utc) || "–")}</span>
        <span class="kto">${esc(m.gospodarz)} – ${esc(m.gosc)}</span>
        <span>${m.kursy ? '<span class="znaczek">kursy</span> ' : ""}<span class="znaczek">${esc(m.liga)}</span></span></a>`;
    }).join("") + `</div>`;
  }
  h += `<p><button class="drugi" id="dalej">Pokaż kolejne 7 dni</button> <span class="cicho male">Widać ${stanStrony.dni} dni naprzód.</span></p>`;
  widok.innerHTML = h;
  widok.querySelectorAll("[data-liga]").forEach(b => b.onclick = () => { stanStrony.liga = b.dataset.liga; trasa(); });
  document.getElementById("dalej").onclick = () => { stanStrony.dni += 7; trasa(); };
}

// ---------- mecz ----------
const KLASA_STATUSU = { "nie gra": "niegra", "niepewny": "niepewny", "gra": "" };
const RYNKI_KURSOW = { pilka: ["1x2", "handicap", "suma"], hokej: ["1x2", "zwyciezca", "handicap", "suma"], koszykowka: ["zwyciezca", "handicap", "suma"] };
const NAZWY_RYNKOW = { "1x2": "1X2 (czas regulaminowy)", zwyciezca: "Zwycięzca (z dogrywką)", handicap: "Handicap", suma: "Suma" };
const STRONY = { "1x2": [["1", "1"], ["X", "X"], ["2", "2"]], zwyciezca: [["1", "1 (gospodarz)"], ["2", "2 (gość)"]],
  handicap: [["1", "1 (gospodarz)"], ["2", "2 (gość)"]], suma: [["powyzej", "powyżej"], ["ponizej", "poniżej"]] };

function wierszTypu(t) {
  const zwrot = t.p_zwrot > 0.005 ? ` <span class="cicho male">(zwrot ${proc(t.p_zwrot, 0)})</span>` : "";
  return `<tr class="typ"><td class="p" style="--ile:${t.p == null ? 0 : (t.p * 100).toFixed(1)}%">${proc(t.p)}</td>
    <td class="przedzial">${t.dol == null ? "" : `${liczba(t.dol * 100)}–${liczba(t.gora * 100)}`}</td><td>${esc(t.nazwa)}${zwrot}</td></tr>`;
}

function opisKursu(k) {
  if (k.typ) return k.typ.nazwa;
  const linia = k.linia == null ? "" : " " + (k.rynek === "handicap" ? zeZnakiem(k.linia, 2).replace(/,?0+$/, "") : liczba(k.linia, 2).replace(/,?0+$/, ""));
  return `${NAZWY_RYNKOW[k.rynek] || k.rynek}: ${k.strona}${linia}`;
}

function rysujTypy(m) {
  const typy = m.typy.filter(t => (!stanStrony.grupa || t.grupa === stanStrony.grupa) && (!stanStrony.okres || t.okres === stanStrony.okres) &&
    (!stanStrony.szukaj || t.nazwa.toLowerCase().includes(stanStrony.szukaj.toLowerCase())));
  document.getElementById("typy-ile").textContent = `Pokazane: ${typy.length} z ${m.typy.length} typów, od najwyższej szansy.`;
  document.getElementById("typy-tabela").innerHTML = typy.map(wierszTypu).join("") || `<tr><td colspan="3" class="cicho">Żaden typ nie pasuje do wyboru.</td></tr>`;
}

async function widokMecz(nr, parametry) {
  widok.innerHTML = `<p class="cicho">Liczę mecz…</p>`;
  const m = await api(`/api/mecz?${parametry}`);
  if (nr !== licznikWidokow) return;
  const przelicz = () => widokMecz(++licznikWidokow, parametry).catch(pokazBlad);
  const okresyWTypach = new Set(m.typy.map(t => t.okres));
  const nazwaOkresu = Object.fromEntries(m.okresy.map(o => [o.kod, o.nazwa]));
  if (stanStrony.grupa && !m.grupy.includes(stanStrony.grupa)) stanStrony.grupa = "";
  if (stanStrony.okres && !okresyWTypach.has(stanStrony.okres)) stanStrony.okres = "";

  let h = `<p class="male"><a href="#/">‹ Mecze</a></p>
    <h1>${esc(m.gospodarz)} (1) – ${esc(m.gosc)} (2)</h1>
    <div class="cicho">${esc(m.liga)} · ${m.z_terminarza ? esc(m.start_utc ? dataCzas(m.start_utc) : m.data) : `${esc(m.data)}, mecz spoza pobranego terminarza`}${m.neutralny ? " · boisko neutralne" : ""}</div>
    <div class="prognoza liczby">
      <div><b>${liczba(m.prognoza.gospodarz)} : ${liczba(m.prognoza.gosc)}</b><span>prognoza wyniku</span></div>
      <div><b>${liczba(m.prognoza.suma)}</b><span>suma</span></div>
      <div><b>${zeZnakiem(m.prognoza.roznica)}</b><span>różnica (plus = gospodarz)</span></div>
    </div>
    <p class="cicho male">Wyniki w bazie do ${esc(m.dane_do)} · ${m.symulacji.toLocaleString("pl-PL")} symulacji${m.poprawki.map(p => ` · wliczone: ${esc(p.nazwa)} ${zeZnakiem(p.wartosc, 2)}`).join("")}</p>`;
  h += m.ostrzezenia.map(o => `<div class="uwaga">${esc(o)}</div>`).join("");

  // braki
  const ileBrakow = m.braki.gospodarz.lista.length + m.braki.gosc.lista.length;
  h += `<details class="karta" id="sek-braki"><summary>Braki zawodników (${ileBrakow})</summary>
    <p class="cicho male">Informacja. Nie zmienia jeszcze procentów. Twój wpis wygrywa z pobranym.</p>`;
  for (const s of ["gospodarz", "gosc"]) {
    const b = m.braki[s];
    h += `<h3>${esc(b.druzyna)} <span class="cicho male">${b.dzien ? `stan z ${esc(b.dzien)}` : "dla tej ligi nie ma pobieranej listy, tylko ręczne wpisy"}</span></h3>`;
    h += b.lista.map(x => `<div class="wiersz-braku"><span class="kto">${esc(x.zawodnik)}${x.pozycja ? ` <span class="cicho male">${esc(x.pozycja)}</span>` : ""}</span>
        <span class="status ${KLASA_STATUSU[x.status] ?? ""}">${esc(x.status)}${x.reczne ? ", ręcznie" : ""}</span>
        ${x.uraz ? `<span class="cicho male">${esc(x.uraz)}</span>` : ""}${x.powrot ? `<span class="cicho male">powrót: ${esc(x.powrot)}</span>` : ""}
        <select data-brak="${esc(b.druzyna)}" data-zawodnik="${esc(x.zawodnik)}" aria-label="Zmień status">
          ${["nie gra", "niepewny", "gra"].map(st => `<option ${st === x.status ? "selected" : ""}>${st}</option>`).join("")}</select></div>`).join("")
      || `<div class="cicho male">${b.dzien ? "Nikt nie jest zgłoszony." : "Brak wpisów."}</div>`;
  }
  h += `<form class="formularz" id="f-brak"><label>Drużyna<select name="druzyna"><option>${esc(m.gospodarz)}</option><option>${esc(m.gosc)}</option></select></label>
      <label>Zawodnik<input name="zawodnik" required autocomplete="off"></label>
      <label class="waski">Status<select name="status"><option>nie gra</option><option>niepewny</option></select></label>
      <button>Dodaj</button></form></details>`;

  // kursy
  h += `<details class="karta" id="sek-kursy" ${m.kursy.length ? "open" : ""}><summary>Kursy (${m.kursy.length})</summary>`;
  if (m.kursy.length) {
    h += `<p class="cicho male">Obok kursu szansa modelu dla dokładnie tego typu. Kursy nie zmieniają procentów.</p><div class="przewin"><table>
      <tr><th>Szansa</th><th>Kurs</th><th>Typ</th><th>Skąd</th></tr>` + m.kursy.map(k => `<tr>
        <td class="p">${k.typ ? proc(k.typ.p) : "?"}</td><td class="liczby"><b>${liczba(k.kurs, 2)}</b></td><td>${esc(opisKursu(k))}</td>
        <td class="cicho male">${esc(k.bukmacher)}${k.pobrano ? "<br>" + esc(krotko(k.pobrano)) : ""}</td></tr>`).join("") + `</table></div>`;
  } else h += `<p class="cicho male">Dla tego meczu nie ma pobranych kursów.</p>`;
  if (m.mecz_id) {
    const rynki = RYNKI_KURSOW[m.dyscyplina];
    h += `<form class="formularz" id="f-kurs"><label>Rynek<select name="rynek">${rynki.map(r => `<option value="${r}">${esc(NAZWY_RYNKOW[r])}</option>`).join("")}</select></label>
      <label class="waski">Strona<select name="strona"></select></label>
      <label class="waski" id="l-linia">Linia<input name="linia" inputmode="decimal" placeholder="np. 2,5"></label>
      <label class="waski">Kurs<input name="kurs" inputmode="decimal" required placeholder="np. 1,85"></label>
      <button>Zapisz kurs</button></form>`;
  } else h += `<p class="cicho male">Kurs można zapisać tylko dla meczu z terminarza.</p>`;
  h += `</details>`;

  // własna linia
  h += `<details class="karta" id="sek-linia"><summary>Własna linia</summary>
    <p class="cicho male">Wpisz linię od bukmachera, a policzę szansę obu stron.</p>
    <form class="formularz" id="f-linia"><label>Rynek<select name="rynek"><option value="suma">Suma</option><option value="handicap">Handicap gospodarza</option>
      <option value="suma1">Suma gospodarza</option><option value="suma2">Suma gościa</option></select></label>
      <label>Okres<select name="okres">${m.okresy.map(o => `<option value="${o.kod}">${esc(o.nazwa)}</option>`).join("")}</select></label>
      <label class="waski">Linia<input name="linia" inputmode="decimal" required placeholder="np. -1,5"></label>
      <button>Policz</button></form><div id="linia-wynik"></div></details>`;

  // ręczne wpisy
  if (m.reczne.length) {
    h += `<details class="karta"><summary>Twoje ręczne wpisy (${m.reczne.length})</summary>` + m.reczne.map((r, i) =>
      `<div class="wiersz-braku"><span class="kto">${esc(r.opis)}</span><button class="drugi maly" data-usun="${i}">Usuń</button></div>`).join("") + `</details>`;
  }

  // typy
  h += `<section class="karta"><h2>Wszystkie typy</h2>
    <div class="zetony" style="margin-top:8px"><button class="zeton" data-grupa="">Wszystkie</button>${m.grupy.map(g => `<button class="zeton" data-grupa="${esc(g)}">${esc(g)}</button>`).join("")}</div>
    <div class="formularz" style="margin-top:0"><label>Okres<select id="typy-okres"><option value="">wszystkie</option>
      ${[...m.okresy.map(o => o.kod).filter(o => okresyWTypach.has(o)), ...[...okresyWTypach].filter(o => !nazwaOkresu[o])].map(o => `<option value="${esc(o)}">${esc(nazwaOkresu[o] || o)}</option>`).join("")}</select></label>
      <label>Szukaj<input id="typy-szukaj" type="search" placeholder="np. powyżej" value="${esc(stanStrony.szukaj)}"></label></div>
    <p class="cicho male" id="typy-ile"></p>
    <table><thead><tr><th>Szansa</th><th>Przedział 80%</th><th>Typ</th></tr></thead><tbody id="typy-tabela"></tbody></table></section>`;
  widok.innerHTML = h;

  // obsługa: typy
  const zaznaczGrupe = () => widok.querySelectorAll("[data-grupa]").forEach(b => b.classList.toggle("tu", b.dataset.grupa === stanStrony.grupa));
  widok.querySelectorAll("[data-grupa]").forEach(b => b.onclick = () => { stanStrony.grupa = b.dataset.grupa; zaznaczGrupe(); rysujTypy(m); });
  const okresEl = document.getElementById("typy-okres");
  okresEl.value = stanStrony.okres;
  okresEl.onchange = () => { stanStrony.okres = okresEl.value; rysujTypy(m); };
  document.getElementById("typy-szukaj").oninput = e => { stanStrony.szukaj = e.target.value; rysujTypy(m); };
  zaznaczGrupe(); rysujTypy(m);

  // obsługa: braki
  const zapiszBrak = async (druzyna, zawodnik, status) => {
    try { await api("/api/reczne/brak", { liga: m.liga, druzyna, zawodnik, status }); sessionStorage.setItem("otwarte", "sek-braki"); przelicz(); }
    catch (e) { alert(e.message); }
  };
  widok.querySelectorAll("[data-brak]").forEach(s => s.onchange = () => zapiszBrak(s.dataset.brak, s.dataset.zawodnik, s.value));
  document.getElementById("f-brak").onsubmit = e => { e.preventDefault(); const f = new FormData(e.target); zapiszBrak(f.get("druzyna"), f.get("zawodnik"), f.get("status")); };

  // obsługa: kursy
  const fk = document.getElementById("f-kurs");
  if (fk) {
    const ustawStrony = () => {
      fk.strona.innerHTML = STRONY[fk.rynek.value].map(([w, n]) => `<option value="${w}">${esc(n)}</option>`).join("");
      document.getElementById("l-linia").style.display = ["handicap", "suma"].includes(fk.rynek.value) ? "" : "none";
    };
    fk.rynek.onchange = ustawStrony; ustawStrony();
    fk.onsubmit = async e => {
      e.preventDefault();
      const zLinia = ["handicap", "suma"].includes(fk.rynek.value);
      const linia = zLinia ? naLiczbe(fk.linia.value) : null, kurs = naLiczbe(fk.kurs.value);
      if (kurs == null || (zLinia && linia == null)) { alert("Wpisz liczby, np. 2,5 i 1,85."); return; }
      try { await api("/api/reczne/kurs", { mecz_id: m.mecz_id, rynek: fk.rynek.value, strona: fk.strona.value, linia, kurs }); sessionStorage.setItem("otwarte", "sek-kursy"); przelicz(); }
      catch (err) { alert(err.message); }
    };
  }
  widok.querySelectorAll("[data-usun]").forEach(b => b.onclick = async () => {
    const r = m.reczne[+b.dataset.usun];
    try { await api("/api/reczne/usun", { rodzaj: r.rodzaj, klucz: r.klucz }); przelicz(); } catch (e) { alert(e.message); }
  });

  // obsługa: własna linia
  document.getElementById("f-linia").onsubmit = async e => {
    e.preventDefault();
    const f = e.target, cel = document.getElementById("linia-wynik"), linia = naLiczbe(f.linia.value);
    if (linia == null) { cel.innerHTML = `<div class="blad">Wpisz linię jako liczbę, np. 2,5.</div>`; return; }
    const q = new URLSearchParams(parametry); q.set("rynek", f.rynek.value); q.set("okres", f.okres.value); q.set("linia", linia);
    try {
      const { typy } = await api(`/api/linia?${q}`);
      cel.innerHTML = `<table style="margin-top:8px">${typy.map(wierszTypu).join("")}</table>`;
    } catch (err) { cel.innerHTML = `<div class="blad">${esc(err.message)}</div>`; }
  };

  const otworz = sessionStorage.getItem("otwarte");
  if (otworz && document.getElementById(otworz)) { document.getElementById(otworz).open = true; sessionStorage.removeItem("otwarte"); }
}

// ---------- własny mecz ----------
async function widokWlasny(nr) {
  const s = await api("/api/stan");
  if (nr !== licznikWidokow) return;
  if (!s.ligi.length) { widok.innerHTML = `<p class="cicho">Baza jest pusta. Pobierz dane w zakładce Dane.</p>`; return; }
  widok.innerHTML = `<h1>Własny mecz</h1><p class="cicho">Dla meczu, którego nie ma w terminarzu. Liczę z wyników, które są w bazie.</p>
    <form class="karta" id="f-wlasny"><div class="formularz" style="margin-top:0">
      <label>Liga<select name="liga">${s.ligi.map(l => `<option>${esc(l.liga)}</option>`).join("")}</select></label>
      <label>Gospodarz (1)<select name="gosp"></select></label><label>Gość (2)<select name="gosc"></select></label>
      <label>Dzień meczu<input type="date" name="data" value="${dzienLokalny(new Date())}"></label>
      <label style="flex-direction:row;display:flex;align-items:center;gap:6px"><input type="checkbox" name="neutralny"> boisko neutralne</label>
      <button>Policz</button></div>
      <p class="cicho male">Dzień ma znaczenie w NBA i NHL: od niego zależy, czy drużyna gra dzień po dniu.</p></form>`;
  const f = document.getElementById("f-wlasny");
  const ustaw = () => {
    const dr = s.ligi.find(l => l.liga === f.liga.value).druzyny;
    const opcje = dr.map(d => `<option>${esc(d)}</option>`).join("");
    f.gosp.innerHTML = opcje; f.gosc.innerHTML = opcje; if (dr.length > 1) f.gosc.selectedIndex = 1;
  };
  f.liga.onchange = ustaw; ustaw();
  f.onsubmit = e => {
    e.preventDefault();
    if (f.gosp.value === f.gosc.value) { alert("Wybierz dwie różne drużyny."); return; }
    const q = new URLSearchParams({ liga: f.liga.value, gosp: f.gosp.value, gosc: f.gosc.value, data: f.data.value });
    if (f.neutralny.checked) q.set("neutralny", "1");
    location.hash = `#/mecz?${q}`;
  };
}

// ---------- dane ----------
const NAZWY_DYSCYPLIN = { pilka: "piłka nożna", hokej: "hokej", koszykowka: "koszykówka" };
async function widokDane(nr) {
  const s = await odswiezPasek();
  if (nr !== licznikWidokow || !s) { if (!s) throw new TypeError("brak serwera"); return; }
  const o = s.odswiezanie;
  let h = `<h1>Dane</h1><div class="karta"><div class="przewin"><table>
    <tr><th>Liga</th><th>Mecze</th><th>Ostatni wynik</th><th>Terminarz</th><th>Braki</th></tr>` + s.ligi.map(l => `<tr>
      <td><b>${esc(l.liga)}</b><br><span class="cicho male">${esc(NAZWY_DYSCYPLIN[l.dyscyplina] || l.dyscyplina)}</span></td>
      <td class="liczby">${l.mecze}</td><td class="liczby">${esc(l.ostatni_mecz)}</td>
      <td class="liczby">${l.terminarz || "brak"}</td>
      <td>${l.braki_dzien ? `${l.braki} <span class="cicho male">(${esc(l.braki_dzien)})</span>` : '<span class="cicho male">tylko ręcznie</span>'}</td></tr>`).join("") + `</table></div></div>
    <div class="karta"><h2>Odświeżanie</h2>
      <p class="cicho male">Pobiera wyniki, terminarz, kursy i braki ze wszystkich źródeł. Zwykle trwa poniżej minuty, pierwsze pobranie dużo dłużej. Bez internetu aplikacja liczy na ostatnich danych.</p>
      <button id="odswiez" ${o.w_toku ? "disabled" : ""}>${o.w_toku ? "Trwa odświeżanie…" : "Odśwież dane teraz"}</button>
      ${o.koniec ? `<p class="${o.kod ? "uwaga" : "cicho male"}">Ostatnie odświeżanie ze strony: ${esc(dataCzas(o.koniec))}, ${o.kod ? "z błędami (szczegóły niżej)" : "bez błędów"}.</p><pre>${esc(o.wynik)}</pre>` : ""}
    </div>`;
  widok.innerHTML = h;
  document.getElementById("odswiez").onclick = async () => { try { await api("/api/odswiez", {}); } catch (e) { alert(e.message); } trasa(); };
  if (o.w_toku) setTimeout(() => { if (nr === licznikWidokow) trasa(); }, 5000);
}

// ---------- trasy ----------
function trasa() {
  const nr = ++licznikWidokow;
  const [sciezka, parametry = ""] = (location.hash.slice(1) || "/").split("?");
  const nazwa = sciezka === "/mecz" ? "mecze" : sciezka === "/wlasny" ? "wlasny" : sciezka === "/dane" ? "dane" : "mecze";
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("tu", a.dataset.widok === nazwa));
  let p;
  if (sciezka === "/mecz") p = widokMecz(nr, parametry);
  else if (sciezka === "/wlasny") p = widokWlasny(nr);
  else if (sciezka === "/dane") p = widokDane(nr);
  else p = widokMecze(nr);
  p.catch(e => { if (nr === licznikWidokow) pokazBlad(e); });
  if (sciezka !== "/dane") odswiezPasek();
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); trasa(); });
trasa();
