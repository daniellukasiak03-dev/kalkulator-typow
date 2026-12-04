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

const przyciskZapisu = (t, kurs, buk) => t && t.p != null ? `<button class="plus" title="Zapisz typ w dzienniku" aria-label="Zapisz typ w dzienniku"
  data-zapisz="${esc(t.kod)}" data-nazwa="${esc(t.nazwa)}" data-p="${t.p}" data-kurs="${kurs ?? ""}" data-buk="${esc(buk ?? "")}">+</button>` : "";
function wierszTypu(t) {
  const zwrot = t.p_zwrot > 0.005 ? ` <span class="cicho male">(zwrot ${proc(t.p_zwrot, 0)})</span>` : "";
  return `<tr class="typ"><td class="p" style="--ile:${t.p == null ? 0 : (t.p * 100).toFixed(1)}%">${proc(t.p)}</td>
    <td class="przedzial">${t.dol == null ? "" : `${liczba(t.dol * 100)}–${liczba(t.gora * 100)}`}</td><td>${esc(t.nazwa)}${zwrot}</td>
    <td class="plus">${przyciskZapisu(t)}</td></tr>`;
}

// ---------- okno zapisu typu w dzienniku ----------
const okno = document.getElementById("okno"), oknoF = document.getElementById("okno-f");
let oknoZapis = null;
const zl = x => x == null ? "?" : liczba(x, 2) + " zł";
function przeliczWyplate() {
  const kurs = naLiczbe(oknoF.kurs.value), stawka = naLiczbe(oknoF.stawka.value), el = document.getElementById("okno-wyplata");
  if (kurs > 1 && stawka > 0) {
    const wyplata = stawka * (1 - PODATEK) * kurs;
    el.textContent = `Przy trafieniu wypłata ${zl(wyplata)}, czyli ${wyplata >= stawka ? "zysk" : "strata"} ${zl(Math.abs(wyplata - stawka))} po 12% podatku od stawki.` +
      (kurs < 1 / (1 - PODATEK) ? " Przy tym kursie trafiony typ i tak daje stratę." : "");
  } else el.textContent = "Kurs i stawka nie są wymagane: bez nich typ liczy się do trafności i kalibracji, ale nie do bilansu.";
}
const PODATEK = 0.12;
oknoF.kurs.oninput = oknoF.stawka.oninput = przeliczWyplate;
document.getElementById("okno-anuluj").onclick = () => okno.close();
function otworzOkno(tytul, opis, wartosci, zapisz) {
  document.getElementById("okno-tytul").textContent = tytul;
  document.getElementById("okno-opis").textContent = opis;
  for (const k of ["kurs", "stawka", "bukmacher", "notatka"]) oknoF[k].value = wartosci[k] == null ? "" : String(wartosci[k]).replace(".", k === "kurs" || k === "stawka" ? "," : ".");
  if (!wartosci.bukmacher && !wartosci.edycja) oknoF.bukmacher.value = localStorage.getItem("bukmacher") || "";
  document.getElementById("okno-blad").hidden = true;
  oknoZapis = zapisz; przeliczWyplate(); okno.showModal();
}
oknoF.onsubmit = async e => {
  e.preventDefault();
  const blad = document.getElementById("okno-blad");
  const pole = n => oknoF[n].value.trim() === "" ? null : naLiczbe(oknoF[n].value);
  if ((oknoF.kurs.value.trim() && pole("kurs") == null) || (oknoF.stawka.value.trim() && pole("stawka") == null)) {
    blad.textContent = "Kurs i stawkę wpisz jako liczby, np. 1,85 i 20."; blad.hidden = false; return;
  }
  try {
    await oknoZapis({ kurs: pole("kurs"), stawka: pole("stawka"), bukmacher: oknoF.bukmacher.value.trim() || null, notatka: oknoF.notatka.value.trim() || null });
    if (oknoF.bukmacher.value.trim()) localStorage.setItem("bukmacher", oknoF.bukmacher.value.trim());
    okno.close();
  } catch (err) { blad.textContent = err.message; blad.hidden = false; }
};
let biezacyMecz = null;
widok.addEventListener("click", e => {
  const b = e.target.closest("[data-zapisz]");
  if (!b || !biezacyMecz) return;
  const m = biezacyMecz.m, q = Object.fromEntries(new URLSearchParams(biezacyMecz.parametry));
  const obcy = b.dataset.buk && b.dataset.buk !== "ręcznie";
  otworzOkno(b.dataset.nazwa, `${m.gospodarz} – ${m.gosc} · szansa modelu ${proc(+b.dataset.p)}` + (obcy ? ` · kurs z ${b.dataset.buk}: wpisz kurs swojego bukmachera` : ""),
    { kurs: obcy ? null : (b.dataset.kurs || null) }, async dane => {
      await api("/api/dziennik", { liga: q.liga, gosp: q.gosp, gosc: q.gosc, data: q.data || null, neutralny: !!q.neutralny, kod: b.dataset.zapisz, ...dane });
      b.textContent = "✓"; b.disabled = true;
    });
});

function opisKursu(k) {
  if (k.typ) return k.typ.nazwa;
  const linia = k.linia == null ? "" : " " + (k.rynek === "handicap" ? zeZnakiem(k.linia, 2).replace(/,?0+$/, "") : liczba(k.linia, 2).replace(/,?0+$/, ""));
  return `${NAZWY_RYNKOW[k.rynek] || k.rynek}: ${k.strona}${linia}`;
}

function rysujTypy(m) {
  const typy = m.typy.filter(t => (!stanStrony.grupa || t.grupa === stanStrony.grupa) && (!stanStrony.okres || t.okres === stanStrony.okres) &&
    (!stanStrony.szukaj || t.nazwa.toLowerCase().includes(stanStrony.szukaj.toLowerCase())));
  document.getElementById("typy-ile").textContent = `Pokazane: ${typy.length} z ${m.typy.length} typów, od najwyższej szansy.`;
  document.getElementById("typy-tabela").innerHTML = typy.map(wierszTypu).join("") || `<tr><td colspan="4" class="cicho">Żaden typ nie pasuje do wyboru.</td></tr>`;
}

async function widokMecz(nr, parametry) {
  widok.innerHTML = `<p class="cicho">Liczę mecz…</p>`;
  const m = await api(`/api/mecz?${parametry}`);
  if (nr !== licznikWidokow) return;
  biezacyMecz = { m, parametry };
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
    <p class="cicho male">${m.braki_wliczone
      ? "Status „nie gra” u zawodnika z rotacji zmienia procenty: obok widać, o ile punktów różnicy drużyna jest przez to słabsza względem tego, co model już zna (zawodnik nieobecny od dawna jest już w ocenie drużyny, więc daje niewiele). Status „niepewny” nie jest wliczany: jeśli wiesz, że nie zagra, zmień go na „nie gra”."
      : "Informacja. W tej lidze braki nie zmieniają procentów, bo ich wpływu nie da się obronić na danych."} Twój wpis wygrywa z pobranym.</p>`;
  for (const s of ["gospodarz", "gosc"]) {
    const b = m.braki[s];
    h += `<h3>${esc(b.druzyna)} <span class="cicho male">${b.dzien ? `stan z ${esc(b.dzien)}` : "dla tej ligi nie ma pobieranej listy, tylko ręczne wpisy"}</span></h3>`;
    h += b.lista.map(x => `<div class="wiersz-braku"><span class="kto">${esc(x.zawodnik)}${x.pozycja ? ` <span class="cicho male">${esc(x.pozycja)}</span>` : ""}</span>
        <span class="status ${KLASA_STATUSU[x.status] ?? ""}">${esc(x.status)}${x.reczne ? ", ręcznie" : ""}</span>
        ${m.braki_wliczone ? `<span class="male liczby">${x.wliczony ? (x.status === "nie gra" ? `<b>${zeZnakiem(x.punkty_roznicy)} pkt</b>` : `gdyby nie grał: ${zeZnakiem(x.punkty_roznicy)} pkt`) + ` <span class="cicho">(śr. ${liczba(x.srednio_pkt)} pkt, grał w ${proc(x.gral_w, 0)} meczów)</span>` : '<span class="cicho">poza rotacją, bez wpływu</span>'}</span>` : ""}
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
      <tr><th>Szansa</th><th>Kurs</th><th>Typ</th><th>Skąd</th><th></th></tr>` + m.kursy.map(k => `<tr>
        <td class="p">${k.typ ? proc(k.typ.p) : "?"}</td><td class="liczby"><b>${liczba(k.kurs, 2)}</b></td><td>${esc(opisKursu(k))}</td>
        <td class="cicho male">${esc(k.bukmacher)}${k.pobrano ? "<br>" + esc(krotko(k.pobrano)) : ""}</td>
        <td class="plus">${przyciskZapisu(k.typ, k.kurs, k.bukmacher)}</td></tr>`).join("") + `</table></div>`;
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
    <table><thead><tr><th>Szansa</th><th>Przedział 80%</th><th>Typ</th><th></th></tr></thead><tbody id="typy-tabela"></tbody></table>
    <p class="cicho male">Przycisk + zapisuje typ w dzienniku razem z szansą modelu z tej chwili.</p></section>`;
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

// ---------- dziennik ----------
const stanDziennika = { filtr: "" };
const NAZWY_WYNIKOW = { wygrany: "wygrany", przegrany: "przegrany", zwrot: "zwrot" };
const zeZnakiemZl = x => x == null ? "" : `<span class="${x > 0 ? "plusem" : x < 0 ? "minusem" : ""}">${zeZnakiem(x, 2)} zł</span>`;
function tabelaKalibracji(kosze) {
  return `<div class="przewin"><table><tr><th>Szansa modelu</th><th class="num">Typów</th><th class="num">Model średnio</th><th class="num">Weszło</th><th class="num">Różnica</th></tr>` +
    kosze.map(k => `<tr><td>${Math.round(k.od * 100)}–${Math.round(k.do * 100)}%</td><td class="num">${k.n.toLocaleString("pl-PL")}</td><td class="num">${proc(k.model)}</td>
      <td class="num">${proc(k.weszlo)}</td><td class="num">${zeZnakiem((k.weszlo - k.model) * 100)} pp</td></tr>`).join("") + `</table></div>`;
}
async function widokDziennik(nr) {
  const d = await api("/api/dziennik");
  if (nr !== licznikWidokow) return;
  biezacyMecz = null;
  const p = d.podsumowanie, przelicz = () => trasa();
  document.getElementById("bukmacherzy").innerHTML = [...new Set(d.wpisy.map(w => w.bukmacher).filter(Boolean))].map(b => `<option value="${esc(b)}">`).join("");
  let h = `<h1>Dziennik typów</h1>`;
  if (!d.wpisy.length) h += `<p class="cicho">Dziennik jest pusty. Typ zapisujesz przyciskiem + w widoku meczu. Zapisuje się też szansa modelu z tej chwili, a po meczu typ rozlicza się sam z wyniku.</p>`;
  else {
    h += `<div class="kafle liczby">
      <div><b>${p.wszystkie}</b><span>typów, w tym ${p.otwarte} czeka na wynik${p.zwroty ? `, ${p.zwroty} zwrotów` : ""}</span></div>
      <div><b>${p.rozstrzygniete ? `${p.trafione} z ${p.rozstrzygniete}` : "–"}</b><span>trafione${p.rozstrzygniete ? ` (${proc(p.trafione / p.rozstrzygniete)})` : ""}</span></div>
      <div><b>${p.rozstrzygniete ? liczba(p.oczekiwane_trafienia) : "–"}</b><span>tyle trafień zapowiadał model${p.rozstrzygniete ? ` (średnio ${proc(p.oczekiwane_trafienia / p.rozstrzygniete)})` : ""}</span></div>
      <div><b>${p.z_kursem_i_stawka ? zeZnakiemZl(p.bilans) : "–"}</b><span>bilans po podatku${p.z_kursem_i_stawka ? `, obrót ${zl(p.obrot)}, zwrot z obrotu ${zeZnakiem(p.zwrot_z_obrotu * 100)}%` : " (brak rozliczonych typów z kursem i stawką)"}</span></div>
    </div>
    <div class="zetony">${[["", "Wszystkie"], ["otwarte", "Czekają na wynik"], ["rozliczone", "Rozliczone"]].map(([w, n]) =>
      `<button class="zeton ${stanDziennika.filtr === w ? "tu" : ""}" data-filtr="${w}">${n}</button>`).join("")}</div><div class="karta">`;
    const lista = d.wpisy.filter(w => !stanDziennika.filtr || (stanDziennika.filtr === "otwarte") === (w.wynik == null));
    h += lista.map(w => `<div class="wpis">
        <div class="rzad"><b>${esc(w.gospodarz)} – ${esc(w.gosc)}</b><span class="cicho male">${esc(w.liga)} · ${esc(w.start_utc ? dataCzas(w.start_utc) : w.data)}</span>
          <span class="status w-prawo ${w.wynik || ""}">${w.wynik ? esc(NAZWY_WYNIKOW[w.wynik]) + (w.wynik_reczny ? ", ręcznie" : "") : "czeka na wynik"}</span></div>
        <div>${esc(w.nazwa)}</div>
        <div class="rzad cicho male liczby"><span>model: <b>${proc(w.p)}</b></span>${w.kurs ? `<span>kurs ${liczba(w.kurs, 2)}</span>` : ""}${w.stawka ? `<span>stawka ${zl(w.stawka)}</span>` : ""}
          ${w.bukmacher ? `<span>${esc(w.bukmacher)}</span>` : ""}${w.wynik_meczu ? `<span>wynik ${esc(w.wynik_meczu)}</span>` : ""}${w.zysk != null ? `<span>${zeZnakiemZl(w.zysk)}</span>` : ""}</div>
        ${w.notatka ? `<div class="cicho male">${esc(w.notatka)}</div>` : ""}
        ${!w.wynik && w.wynik_meczu ? `<div class="uwaga">Mecz ma wynik, ale tego typu nie umiem rozliczyć sam (brak wyniku części gry w danych). Ustaw wynik ręcznie.</div>` : ""}
        <div class="rzad"><select data-wynik="${w.id}" aria-label="Wynik typu">
            <option value="">${w.wynik_reczny ? "rozlicz z wyniku meczu" : "wynik: automatycznie"}</option>
            ${["wygrany", "przegrany", "zwrot"].map(x => `<option value="${x}" ${w.wynik_reczny && w.wynik === x ? "selected" : ""}>ręcznie: ${x}</option>`).join("")}</select>
          <button class="drugi maly" data-zmien="${w.id}">Zmień kurs i stawkę</button><button class="drugi maly w-prawo" data-usun-wpis="${w.id}">Usuń</button></div>
      </div>`).join("") || `<p class="cicho">Brak typów w tym widoku.</p>`;
    h += `</div>`;
    h += `<details class="karta" ${p.rozstrzygniete ? "open" : ""}><summary>Kalibracja twoich typów</summary>
      <p class="cicho male">Czy typy, którym model dawał np. 70–80%, wchodzą tak często. Liczą się typy rozstrzygnięte, bez zwrotów.${p.rozstrzygniete < 50 ? " Przy tak małej liczbie typów różnice mogą być przypadkiem." : ""}</p>
      ${d.kalibracja.length ? tabelaKalibracji(d.kalibracja) : `<p class="cicho">Jeszcze nie ma rozstrzygniętych typów.</p>`}
      ${d.podzial.some(x => x.rozstrzygniete) ? `<h3>W podziale</h3><div class="przewin"><table><tr><th></th><th class="num">Trafione</th><th class="num">Weszło</th><th class="num">Model</th><th class="num">Bilans</th></tr>` +
        d.podzial.filter(x => x.rozstrzygniete).map(x => `<tr><td>${esc(x.nazwa)} <span class="cicho male">${esc(x.wedlug)}</span></td><td class="num">${x.trafione} z ${x.rozstrzygniete}</td>
          <td class="num">${proc(x.trafione / x.rozstrzygniete)}</td><td class="num">${proc(x.oczekiwane_trafienia / x.rozstrzygniete)}</td><td class="num">${x.z_kursem_i_stawka ? zeZnakiemZl(x.bilans) : "–"}</td></tr>`).join("") + `</table></div>` : ""}
    </details>`;
  }
  const a = d.archiwum;
  h += `<details class="karta" ${a.rozliczone ? "open" : ""}><summary>Kalibracja wszystkich prognoz modelu</summary>
    <p class="cicho male">Przy każdym odświeżaniu danych zapisuję szanse wszystkich typów dla meczów z najbliższych 36 godzin, a po meczu je rozliczam.
      To sprawdzian modelu niezależny od tego, co wybierasz. Typy z jednego meczu zależą od siebie, więc liczy się głównie liczba meczów.</p>
    <p class="male">${a.zapisane ? `Zapisane prognozy: ${a.zapisane} meczów od ${esc(dataCzas(a.od))}, rozliczone: ${a.rozliczone}.` : "Archiwum jest puste: wypełni się przy najbliższym odświeżaniu danych."}</p>
    ${a.tabele.map(t => `<h3>${esc(t.nazwa === "razem" ? "Razem" : NAZWY_DYSCYPLIN[t.nazwa] || t.nazwa)} <span class="cicho male">${t.mecze} meczów</span></h3>${tabelaKalibracji(t.kosze)}`).join("")}
  </details>`;
  widok.innerHTML = h;
  widok.querySelectorAll("[data-filtr]").forEach(b => b.onclick = () => { stanDziennika.filtr = b.dataset.filtr; przelicz(); });
  widok.querySelectorAll("[data-wynik]").forEach(s => s.onchange = async () => {
    try { await api(`/api/dziennik/${s.dataset.wynik}/wynik`, { wynik: s.value || null }); } catch (e) { alert(e.message); } przelicz(); });
  widok.querySelectorAll("[data-usun-wpis]").forEach(b => b.onclick = async () => {
    if (!confirm("Usunąć ten typ z dziennika?")) return;
    try { await api(`/api/dziennik/${b.dataset.usunWpis}/usun`, {}); } catch (e) { alert(e.message); } przelicz(); });
  widok.querySelectorAll("[data-zmien]").forEach(b => b.onclick = () => {
    const w = d.wpisy.find(x => x.id === +b.dataset.zmien);
    otworzOkno(w.nazwa, `${w.gospodarz} – ${w.gosc} · szansa modelu ${proc(w.p)} (nie zmienia się)`, { ...w, edycja: true },
      async dane => { await api(`/api/dziennik/${w.id}/zmien`, dane); przelicz(); });
  });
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
  const nazwa = sciezka === "/mecz" ? "mecze" : sciezka === "/wlasny" ? "wlasny" : sciezka === "/dane" ? "dane" : sciezka === "/dziennik" ? "dziennik" : "mecze";
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("tu", a.dataset.widok === nazwa));
  let p;
  if (sciezka === "/mecz") p = widokMecz(nr, parametry);
  else if (sciezka === "/wlasny") p = widokWlasny(nr);
  else if (sciezka === "/dane") p = widokDane(nr);
  else if (sciezka === "/dziennik") p = widokDziennik(nr);
  else p = widokMecze(nr);
  p.catch(e => { if (nr === licznikWidokow) pokazBlad(e); });
  if (sciezka !== "/dane") odswiezPasek();
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); trasa(); });
trasa();
