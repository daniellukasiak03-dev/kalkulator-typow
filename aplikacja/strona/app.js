"use strict";
// Strona Kalkulatora typów. Bez zewnętrznych bibliotek: działa także bez internetu.

const widok = document.getElementById("widok");
const stanStrony = { dysc: localStorage.getItem("dysc") || "", liga: "", dni: 7, grupa: "", okres: "", szukaj: "",
  zk: "typy", hist: { ile: 6, domA: false, wyjB: false, liga: false, h2hDom: false, czesc: "razem" } };
let licznikWidokow = 0;

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const proc = (p, miejsc = 1) => p == null ? "?" : (p * 100).toFixed(miejsc).replace(".", ",") + "%";
const liczba = (x, miejsc = 1) => x == null ? "?" : Number(x).toFixed(miejsc).replace(".", ",");
const zeZnakiem = (x, miejsc = 1) => (x > 0 ? "+" : "") + liczba(x, miejsc);
const naLiczbe = s => { const x = parseFloat(String(s).replace(",", ".").trim()); return Number.isFinite(x) ? x : null; };

// ---------- wersja bez komputera (pliki z `python -m aplikacja.eksport`): tylko odczyt gotowych prognoz ----------
const STATYCZNA = window.STATYCZNA || null;
if (STATYCZNA) document.documentElement.classList.add("statyczna");
const BEZ_KOMPUTERA = "Ta funkcja działa tylko w wersji uruchomionej na komputerze. Tu są gotowe prognozy z ostatniego przeliczenia.";
function skrot(tekst) {            // ta sama funkcja co w aplikacja/eksport.py
  let a = 0x811c9dc5, b = 0x01000193;
  for (const bajt of new TextEncoder().encode(tekst)) { a = Math.imul(a ^ bajt, 0x01000193) >>> 0; b = Math.imul(b ^ bajt, 0x811c9dc5) >>> 0; }
  return a.toString(16).padStart(8, "0") + b.toString(16).padStart(8, "0");
}
async function apiStatyczne(sciezka, dane) {
  if (dane !== undefined) throw new Error(BEZ_KOMPUTERA);
  const [adres, zapytanie = ""] = sciezka.split("?");
  const q = Object.fromEntries(new URLSearchParams(zapytanie));
  let plik;
  if (adres === "/api/stan") plik = "dane/stan.json";
  else if (adres === "/api/mecze") plik = "dane/mecze.json";
  else if (adres === "/api/mecz" && !q.live) plik = `dane/mecz/${skrot([q.liga, q.gosp, q.gosc, q.data || "", q.neutralny ? 1 : 0].join("|"))}.json`;
  else if (adres === "/api/historia") plik = `dane/historia/${skrot([q.liga, q.gosp, q.gosc].join("|"))}.json`;
  else if (adres === "/api/tabela") plik = `dane/tabela/${skrot(q.liga)}.json`;
  else throw new Error(BEZ_KOMPUTERA);
  const odp = await fetch(plik, { cache: "no-cache" });
  if (odp.status === 404) throw new Error(adres === "/api/mecz" ? "Tego meczu nie było w ostatnim przeliczeniu (liczone są mecze z najbliższych dni z terminarza)." : "Brak danych w ostatnim przeliczeniu.");
  if (!odp.ok) throw new Error(`Błąd pobierania (${odp.status})`);
  const j = await odp.json();
  if (j && j.blad) throw new Error(j.blad);
  return j;
}

async function api(sciezka, dane) {
  if (STATYCZNA) return apiStatyczne(sciezka, dane);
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
    if (STATYCZNA) {
      const h = (Date.now() - new Date(STATYCZNA.policzono)) / 36e5;
      el.className = "swiezosc" + (h > 36 ? " stare" : "");
      el.textContent = `Wersja bez komputera · policzono ${dataCzas(STATYCZNA.policzono)}` + (h > 36 ? ` (${Math.floor(h / 24)} dni temu)` : "") +
        " · bez trybu live, kuponu i dziennika";
      return s;
    }
    el.textContent = `Dane pobrane: ${dataCzas(s.ostatnie_pobranie)}` + (godzin > 36 ? ` (${Math.floor(godzin / 24)} dni temu, liczę na tym, co jest)` : "") +
      (s.odswiezanie.w_toku ? " · trwa odświeżanie…" : "");
    return s;
  } catch (e) { el.textContent = ""; return null; }
}

// ---------- lista meczów ----------
async function widokMecze(nr) {
  const [{ mecze }, stanBazy] = await Promise.all([api(`/api/mecze?dni=${stanStrony.dni}`), api("/api/stan").catch(() => null)]);
  if (nr !== licznikWidokow) return;
  const ZAKLADKI = [["", "Wszystkie"], ["pilka", "Piłka nożna"], ["hokej", "Hokej"], ["koszykowka", "Koszykówka"]];
  if (!ZAKLADKI.some(z => z[0] === stanStrony.dysc)) stanStrony.dysc = "";
  const zDyscypliny = mecze.filter(m => !stanStrony.dysc || m.dyscyplina === stanStrony.dysc);
  const ligi = [...new Set(zDyscypliny.map(m => m.liga))].sort();
  if (stanStrony.liga && !ligi.includes(stanStrony.liga)) stanStrony.liga = "";
  const wybrane = zDyscypliny.filter(m => !stanStrony.liga || m.liga === stanStrony.liga);
  const dni = new Map();
  for (const m of wybrane) {
    const d = m.start_utc ? dzienLokalny(new Date(m.start_utc)) : m.data;
    if (!dni.has(d)) dni.set(d, []);
    dni.get(d).push(m);
  }
  let h = `<div class="zakladki">` + ZAKLADKI.map(([k, n]) => `<button class="zakladka ${stanStrony.dysc === k ? "tu" : ""}" data-dysc="${k}">${n}
      <span class="ile">${mecze.filter(m => !k || m.dyscyplina === k).length}</span></button>`).join("") + `</div>
    <div class="zetony"><button class="zeton ${stanStrony.liga ? "" : "tu"}" data-liga="">Wszystkie ligi</button>` +
    ligi.map(l => `<button class="zeton ${stanStrony.liga === l ? "tu" : ""}" data-liga="${esc(l)}">${esc(l)}</button>`).join("") + `</div>`;
  // ligi, które są w bazie, ale nie mają meczów w wybranym okresie (np. po sezonie): bez tego wygląda, jakby ich nie było
  const bezMeczow = stanBazy ? stanBazy.ligi.filter(l => (!stanStrony.dysc || l.dyscyplina === stanStrony.dysc) && !ligi.includes(l.liga)).map(l => l.liga).sort() : [];
  if (STATYCZNA) h += `<p class="cicho male">Policzone są mecze z terminarza na najbliższe ${STATYCZNA.dni} dni. Pozostałe mecze i funkcje (live, kupon, dziennik, własny mecz) są w wersji na komputerze.</p>`;
  else if (bezMeczow.length) h += `<p class="cicho male">W bazie, ale bez meczów w terminarzu na najbliższe ${stanStrony.dni} dni: ${bezMeczow.map(esc).join(", ")}. Mecz takiej ligi policzysz w zakładce Własny mecz.</p>`;
  if (!wybrane.length) h += `<p class="cicho">Brak meczów${stanStrony.dysc ? " tej dyscypliny" : ""} w terminarzu na najbliższe ${stanStrony.dni} dni. Odśwież dane w zakładce Dane albo policz mecz w zakładce Własny mecz.</p>`;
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
  widok.querySelectorAll("[data-dysc]").forEach(b => b.onclick = () => { stanStrony.dysc = b.dataset.dysc; stanStrony.liga = ""; localStorage.setItem("dysc", stanStrony.dysc); trasa(); });
  document.getElementById("dalej").onclick = () => { stanStrony.dni += 7; trasa(); };
}

// ---------- mecz ----------
const KLASA_STATUSU = { "nie gra": "niegra", "niepewny": "niepewny", "gra": "" };
const RYNKI_KURSOW = { pilka: ["1x2", "handicap", "suma"], hokej: ["1x2", "zwyciezca", "handicap", "suma"], koszykowka: ["zwyciezca", "handicap", "suma"] };
const NAZWY_RYNKOW = { "1x2": "1X2 (czas regulaminowy)", zwyciezca: "Zwycięzca (z dogrywką)", handicap: "Handicap", suma: "Suma" };
const STRONY = { "1x2": [["1", "1"], ["X", "X"], ["2", "2"]], zwyciezca: [["1", "1 (gospodarz)"], ["2", "2 (gość)"]],
  handicap: [["1", "1 (gospodarz)"], ["2", "2 (gość)"]], suma: [["powyzej", "powyżej"], ["ponizej", "poniżej"]] };

const przyciskZapisu = (t, kurs, buk) => t && t.p != null ? `<button class="plus" title="Zapisz typ w dzienniku" aria-label="Zapisz typ w dzienniku"
  data-zapisz="${esc(t.kod)}" data-nazwa="${esc(t.nazwa)}" data-p="${t.p}" data-kurs="${kurs ?? ""}" data-buk="${esc(buk ?? "")}">+</button><button class="plus"
  title="Dodaj typ do kuponu" aria-label="Dodaj typ do kuponu" data-kupon="${esc(t.kod)}" data-nazwa="${esc(t.nazwa)}" data-kurs="${buk === "ręcznie" ? kurs ?? "" : ""}">K</button>` : "";

// ---------- kupon (pamiętany w przeglądarce) ----------
const kuponStan = () => { try { return JSON.parse(localStorage.getItem("kupon")) || { pozycje: [] }; } catch (e) { return { pozycje: [] }; } };
const kuponZapisz = k => { localStorage.setItem("kupon", JSON.stringify(k)); kuponLicznik(); };
function kuponLicznik() { const n = kuponStan().pozycje.length; document.getElementById("kupon-ile").textContent = n ? ` (${n})` : ""; }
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
  const k = e.target.closest("[data-kupon]");
  if (k && biezacyMecz) {
    const m = biezacyMecz.m, q = Object.fromEntries(new URLSearchParams(biezacyMecz.parametry)), kupon = kuponStan();
    if (kupon.pozycje.some(z => z.liga === q.liga && z.gosp === q.gosp && z.gosc === q.gosc && (z.data || "") === (q.data || "") && z.kod === k.dataset.kupon)) { k.textContent = "✓"; return; }
    kupon.pozycje.push({ liga: q.liga, gosp: q.gosp, gosc: q.gosc, data: q.data || null, neutralny: !!q.neutralny, kod: k.dataset.kupon,
      nazwa: k.dataset.nazwa, mecz: `${m.gospodarz} – ${m.gosc}`, kurs: naLiczbe(k.dataset.kurs), live: q.live || null, stan: "model" });
    kuponZapisz(kupon); k.textContent = "✓"; k.disabled = true;
    return;
  }
  const b = e.target.closest("[data-zapisz]");
  if (!b || !biezacyMecz) return;
  const m = biezacyMecz.m, q = Object.fromEntries(new URLSearchParams(biezacyMecz.parametry));
  const obcy = b.dataset.buk && b.dataset.buk !== "ręcznie";
  otworzOkno(b.dataset.nazwa, `${m.gospodarz} – ${m.gosc} · szansa modelu ${proc(+b.dataset.p)}` + (obcy ? ` · kurs z ${b.dataset.buk}: wpisz kurs swojego bukmachera` : ""),
    { kurs: obcy ? null : (b.dataset.kurs || null) }, async dane => {
      await api("/api/dziennik", { liga: q.liga, gosp: q.gosp, gosc: q.gosc, data: q.data || null, neutralny: !!q.neutralny, kod: b.dataset.zapisz, live: q.live || null, ...dane });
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
    <p class="cicho male">Wyniki w bazie do ${esc(m.dane_do)} · ${m.symulacji.toLocaleString("pl-PL")} symulacji${m.poprawki.map(p => ` · wliczone: ${esc(p.nazwa)} ${zeZnakiem(p.wartosc, 2)}`).join("")}</p>
    <div class="zakladki" id="zk">${[["typy", "Typy i wyliczenia"], ["mecze", "Ostatnie mecze i H2H"], ["tabela", "Tabela"]].map(([k, n]) =>
      `<button class="zakladka" data-zk="${k}">${n}</button>`).join("")}</div><div id="zk-typy">`;
  const L = m.live, zap = L ? L.zapis.split(",") : [];
  if (m.pogoda) {
    const pg = m.pogoda;
    h += `<p class="cicho male">Pogoda${pg.miasto ? ` (${esc(pg.miasto)})` : ""}, ${pg.rodzaj === "prognoza" ? "prognoza" : "pomiar"} na czas meczu: ${liczba(pg.temperatura)}°C · opad ${liczba(pg.opad)} mm${pg.opad_przed != null ? ` (w 6 godzin przed meczem ${liczba(pg.opad_przed)} mm)` : ""} · wiatr ${liczba(pg.wiatr, 0)} km/h. Tylko informacja, nie zmienia procentów (zmierzony wpływ: README). Pobrano ${esc(dataCzas(pg.pobrano))}.</p>`;
  }
  if (L) h += `<div class="live"><b>Mecz trwa: ${esc(L.opis)}.</b> Prognoza i wszystkie procenty niżej dotyczą końcowego wyniku przy tym stanie.
      <span class="cicho male">Przed meczem prognoza była ${liczba(L.przed_meczem.gospodarz)} : ${liczba(L.przed_meczem.gosc)}.</span></div>
    <div class="uwaga">${esc(L.uwaga)}${L.bez_podzialu ? " Nie podano wyniku z początku tej części gry, więc typów na samą bieżącą część nie liczę." : ""}</div>`;
  else h += m.ostrzezenia.map(o => `<div class="uwaga">${esc(o)}</div>`).join("");
  const czasLive = m.dyscyplina === "pilka" ? ["Minuta meczu", "np. 67"] : m.dyscyplina === "hokej" ? ["Minuta tercji", "np. 12"] : ["Do końca kwarty (min)", "np. 4,5"];
  const czasWpisany = !L ? "" : m.dyscyplina === "pilka" ? +zap[1] + (zap[0] === "2" ? 45 : 0) : m.dyscyplina === "hokej" ? +zap[1] : Math.round((m.minut_czesci - zap[1]) * 100) / 100;
  h += `<details class="karta" id="sek-live" ${L ? "open" : ""}><summary>Mecz trwa (tryb live)</summary>
    <p class="cicho male">Podaj stan meczu, a policzę szanse wszystkich typów dla reszty gry. W przerwie wybierz następną część gry i wpisz czas 0${m.dyscyplina === "koszykowka" ? ` (czyli ${liczba(m.minut_czesci, 0)} minut do końca kwarty)` : m.dyscyplina === "pilka" ? " (dla 2. połowy: minuta 45)" : ""}.</p>
    <form class="formularz" id="f-live">
      <label>Część gry<select name="czesc">${m.czesci.map((c, i) => `<option value="${i + 1}" ${zap[0] == i + 1 ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
      <label class="waski">${czasLive[0]}<input name="czas" inputmode="decimal" required placeholder="${czasLive[1]}" value="${String(czasWpisany).replace(".", ",")}"></label>
      <label class="waski">Wynik teraz<input name="wynik" required placeholder="np. 1:0" value="${L ? `${zap[2]}:${zap[3]}` : ""}" autocomplete="off"></label>
      <label class="waski">Wynik na początku tej części<input name="przed" placeholder="niewymagany" value="${L && zap[4] !== undefined && zap[4] !== "" ? `${zap[4]}:${zap[5]}` : ""}" autocomplete="off"></label>
      <button>Policz na żywo</button>${L ? `<button type="button" class="drugi" id="live-wylacz">Wróć do prognozy sprzed meczu</button>` : ""}</form>
    <div class="blad" id="live-blad" hidden></div></details>`;
  if (L) { m.braki.gospodarz.lista = []; m.braki.gosc.lista = []; }

  // braki
  const ileBrakow = m.braki.gospodarz.lista.length + m.braki.gosc.lista.length;
  h += `<details class="karta" id="sek-braki" ${L ? "hidden" : ""}><summary>Braki zawodników (${ileBrakow})</summary>
    <p class="cicho male">${m.braki_wliczone
      ? "Status „nie gra” u zawodnika z rotacji zmienia procenty: obok widać, o ile punktów różnicy drużyna jest przez to słabsza względem tego, co model już zna (zawodnik nieobecny od dawna jest już w ocenie drużyny, więc daje niewiele). Status „niepewny” nie jest wliczany: jeśli wiesz, że nie zagra, zmień go na „nie gra”."
      : "Informacja. W tej lidze braki nie zmieniają procentów, bo ich wpływu nie da się obronić na danych."} Twój wpis wygrywa z pobranym.</p>`;
  for (const s of ["gospodarz", "gosc"]) {
    const b = m.braki[s];
    h += `<h3>${esc(b.druzyna)} <span class="cicho male">${b.dzien ? `stan z ${esc(b.dzien)}` : "dla tej drużyny nie ma pobranej listy, tylko ręczne wpisy"}</span></h3>`;
    h += b.lista.map(x => `<div class="wiersz-braku"><span class="kto">${esc(x.zawodnik)}${x.pozycja ? ` <span class="cicho male">${esc(x.pozycja)}</span>` : ""}</span>
        <span class="status ${KLASA_STATUSU[x.status] ?? ""}">${esc(x.status)}${x.reczne ? ", ręcznie" : ""}</span>
        ${m.braki_wliczone ? `<span class="male liczby">${x.wliczony ? (x.status === "nie gra" ? `<b>${zeZnakiem(x.punkty_roznicy)} pkt</b>` : `gdyby nie grał: ${zeZnakiem(x.punkty_roznicy)} pkt`) + ` <span class="cicho">(śr. ${liczba(x.srednio_pkt)} pkt, grał w ${proc(x.gral_w, 0)} meczów)</span>` : '<span class="cicho">poza rotacją, bez wpływu</span>'}</span>` : ""}
        ${x.uraz ? `<span class="cicho male">${esc(x.uraz)}</span>` : ""}${x.powrot ? `<span class="cicho male">powrót: ${esc(x.powrot)}</span>` : ""}${x.opis ? `<span class="cicho male">${esc(x.opis)}</span>` : ""}
        <select data-brak="${esc(b.druzyna)}" data-zawodnik="${esc(x.zawodnik)}" aria-label="Zmień status">
          ${["nie gra", "niepewny", "gra"].map(st => `<option ${st === x.status ? "selected" : ""}>${st}</option>`).join("")}</select></div>`).join("")
      || `<div class="cicho male">${b.dzien ? "Nikt nie jest zgłoszony." : "Brak wpisów."}</div>`;
  }
  h += `<form class="formularz" id="f-brak"><label>Drużyna<select name="druzyna"><option>${esc(m.gospodarz)}</option><option>${esc(m.gosc)}</option></select></label>
      <label>Zawodnik<input name="zawodnik" required autocomplete="off"></label>
      <label class="waski">Status<select name="status"><option>nie gra</option><option>niepewny</option></select></label>
      <button>Dodaj</button></form></details>`;

  // kursy
  h += `<details class="karta" id="sek-kursy" ${L ? "hidden" : ""} ${m.kursy.length ? "open" : ""}><summary>Kursy (${m.kursy.length})</summary>`;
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
    h += `<details style="margin-top:10px" id="sek-zrzut"><summary class="male">Wczytaj kursy ze zrzutu ekranu albo z wklejonego tekstu</summary>
      <p class="cicho male">Wybierz zrzut ekranu z kursami tego meczu albo wklej tekst skopiowany ze strony bukmachera. Pokażę, co rozpoznałem, a zapiszę tylko to, co zaznaczysz. Rozpoznaję proste zapisy: 1X2, zwycięzcę, sumy i handicapy.</p>
      <div class="formularz"><label>Zrzut ekranu<input type="file" id="zrzut-plik" accept="image/*"></label>
        <label style="flex-basis:100%">albo tekst<textarea id="zrzut-tekst" rows="3" style="font:inherit;padding:8px;border:1px solid var(--linia);border-radius:9px;background:var(--karta);color:var(--tekst)"></textarea></label>
        <button type="button" id="zrzut-czytaj">Rozpoznaj kursy</button></div><div id="zrzut-wynik"></div></details>`;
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

  // rynki zawodników (wczytywane dopiero po otwarciu)
  if (m.dyscyplina === "koszykowka" && !L) h += `<details class="karta" id="sek-zawodnicy"><summary>Rynki zawodników</summary><div id="zawodnicy-tresc"><p class="cicho">Wczytuję…</p></div></details>`;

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
    <p class="cicho male">Przycisk + zapisuje typ w dzienniku razem z szansą modelu z tej chwili. Przycisk K dodaje typ do kuponu.${L ? " W trybie live pominięte są typy już rozstrzygnięte i typy na zakończone części gry." : ""}</p></section>`;
  widok.innerHTML = h + `</div><div id="zk-mecze" hidden></div><div id="zk-tabela" hidden></div>`;

  // zakładki: ostatnie mecze, H2H i tabela (same fakty z bazy, wczytywane przy pierwszym otwarciu)
  let hist = null;
  const H = stanStrony.hist;
  const dzienKrotko = d => `${d.slice(8, 10)}.${d.slice(5, 7)}.${d.slice(0, 4)}`;
  const blokMeczow = (tytul, lista, filtry, kto) => {
    const wybrane = lista.slice(0, H.ile), n = wybrane.length, pilka = hist.dyscyplina === "pilka", kosz = hist.dyscyplina === "koszykowka";
    const ile = w => wybrane.filter(x => x.wynik === w).length, suma = k => wybrane.reduce((s, x) => s + x[k], 0);
    let t = `<div class="karta"><h2>${tytul}</h2>${filtry ? `<div class="filtry-hist">${filtry}</div>` : ""}`;
    if (!n) return t + `<p class="cicho">Brak meczów w bazie${filtry ? " przy tych ustawieniach" : ""}.</p></div>`;
    t += `<p class="podsum"><span class="wdl z">Z ${ile("Z")}</span>${kosz ? "" : `<span class="wdl r">R ${ile("R")}</span>`}<span class="wdl p">P ${ile("P")}</span>
      <span>${pilka || hist.dyscyplina === "hokej" ? "gole" : "punkty"}: <b>${liczba(suma("za") / n, kosz ? 1 : 2)} – ${liczba(suma("przeciw") / n, kosz ? 1 : 2)}</b> na mecz${kto ? ` (pierwsza liczba: ${esc(kto)})` : ""}</span>
      <span>suma: <b>${liczba((suma("za") + suma("przeciw")) / n, kosz ? 1 : 2)}</b></span>
      ${pilka ? `<span>powyżej 2,5: <b>${wybrane.filter(x => x.g + x.a > 2).length} z ${n}</b></span><span>obie strzelą: <b>${wybrane.filter(x => x.g > 0 && x.a > 0).length} z ${n}</b></span>` : ""}
      ${hist.dyscyplina === "hokej" ? `<span>po dogrywce lub karnych: <b>${wybrane.filter(x => x.po).length} z ${n}</b></span>` : ""}</p>
      <div class="przewin"><table class="hist">` + wybrane.map(x => `<tr><td><span class="wdl ${x.wynik.toLowerCase()}">${x.wynik}</span></td>
        <td class="cicho male">${dzienKrotko(x.data)}${x.ta_liga ? "" : `<br>${esc(x.liga)}`}${x.typ === "playoff" ? "<br>play-off" : ""}${pilka && x.po ? `<br>${x.po === "karne" ? "po karnych" : "po dogrywce"}` : ""}</td>
        <td>${x.u_siebie ? `<b>${esc(x.gospodarz)}</b>` : esc(x.gospodarz)}<br>${x.u_siebie ? esc(x.gosc) : `<b>${esc(x.gosc)}</b>`}</td>
        ${pilka ? `<td class="num cicho">${x.polowa ? `${x.polowa[0]}<br>${x.polowa[1]}` : "–<br>–"}</td>` : ""}
        <td class="num"><b>${x.g}<br>${x.a}</b></td>${pilka ? "" : `<td class="cicho male">${x.po ? (x.po === "karne" ? "po karnych" : "po dogrywce") : ""}</td>`}</tr>`).join("") + `</table></div>`;
    return t + (lista.length < H.ile && !filtry ? "" : "") + `</div>`;
  };
  const pole = (k, opis) => `<label class="haczyk"><input type="checkbox" data-hist="${k}" ${H[k] ? "checked" : ""}> ${opis}</label>`;
  const rysujMecze = () => {
    const filtr = (lista, tylkoStrona, dom) => lista.filter(x => (!tylkoStrona || x.u_siebie === dom) && (!H.liga || x.ta_liga));
    const pilka = hist.dyscyplina === "pilka";
    document.getElementById("zk-mecze").innerHTML = `<div class="filtry-hist" style="margin-top:8px"><label class="haczyk">Ostatnie
        <select data-hist="ile">${[5, 6, 10, 15, 20, 40].map(i => `<option ${i === H.ile ? "selected" : ""}>${i}</option>`).join("")}</select> meczów</label>
        ${pilka ? pole("liga", `tylko ${esc(hist.liga)}`) : ""}</div>` +
      blokMeczow(esc(hist.gospodarz), filtr(hist.mecze_gospodarz, H.domA, true), pole("domA", "tylko u siebie")) +
      blokMeczow(esc(hist.gosc), filtr(hist.mecze_gosc, H.wyjB, false), pole("wyjB", "tylko na wyjeździe")) +
      blokMeczow("Mecze bezpośrednie (H2H)", filtr(hist.h2h, H.h2hDom, true), pole("h2hDom", `tylko gdy gospodarzem ${esc(hist.gospodarz)}`), hist.gospodarz) +
      `<p class="cicho male">Z, R, P i gole są liczone dla drużyny pogrubionej${pilka ? "; kolumna przed wynikiem to wynik do przerwy (kreska: nie mam go w danych); mecz z dopiskiem „po dogrywce” lub „po karnych” ma wynik z golami z dogrywki" : "; wynik końcowy, z dogrywką i karnymi"}.
        Mecze w bazie od ${esc(hist.najstarszy_mecz || "?")}, starszych nie pokażę${pilka ? "; z pucharów są Liga Mistrzów, Liga Europy i Liga Konferencji, bez pucharów krajowych" : ""}.
        To same wyniki: prognoza w zakładce „Typy i wyliczenia” bierze pod uwagę wszystkie mecze, także siłę rywali.</p>`;
  };
  const rysujTabele = () => {
    const t = hist.tabela, cel = document.getElementById("zk-tabela");
    if (!t) { cel.innerHTML = `<div class="karta"><p class="cicho">Dla tej ligi nie mam tabeli (brak meczów bieżącego sezonu w bazie).</p></div>`; return; }
    const kosz = hist.dyscyplina === "koszykowka", hokej = hist.dyscyplina === "hokej", nasze = new Set([hist.gospodarz, hist.gosc]);
    let wiersze = t.druzyny.map((d, i) => ({ d, i })), skrot = "";
    if (wiersze.length > 40) { wiersze = wiersze.filter(w => nasze.has(w.d.druzyna)); skrot = ` Liga ma ${t.druzyny.length} drużyn, więc pokazuję tylko te dwie (miejsce liczone w całej lidze).`; }
    const kom = x => `<td class="num">${x}</td>`;
    cel.innerHTML = `<div class="karta"><div class="zetony" style="margin-top:0">` + [["razem", "Ogółem"], ["dom", "U siebie"], ["wyj", "Na wyjeździe"]].map(([k, n]) =>
        `<button class="zeton ${k === H.czesc ? "tu" : ""}" data-hist-czesc="${k}">${n}</button>`).join("") + `</div><div class="przewin"><table>
      <tr><th>#</th><th>Drużyna</th><th class="num">M</th><th class="num">Z</th>${kosz ? "" : hokej ? `<th class="num">ZD</th><th class="num">PD</th>` : `<th class="num">R</th>`}<th class="num">P</th>
        <th class="num">${kosz ? "Punkty" : "Gole"}</th><th class="num">+/−</th><th class="num">${kosz ? "% zw." : "Pkt"}</th><th class="num">${kosz ? "Śr. pkt" : "Gole na mecz"}</th></tr>` +
      wiersze.map(({ d, i }) => { const c = d[H.czesc]; return `<tr class="${nasze.has(d.druzyna) ? "nasza" : ""}"><td class="liczby">${i + 1}</td><td><b>${esc(d.druzyna)}</b></td>${kom(c.m)}${kom(c.z)}
        ${kosz ? "" : hokej ? kom(c.zd) + kom(c.pd) : kom(c.r)}${kom(c.p)}${kom(`${c.gz}:${c.gs}`)}${kom(zeZnakiem(c.gz - c.gs, 0))}
        ${kom(`<b>${kosz ? (c.m ? proc(c.z / c.m) : "–") : c.pkt}</b>`)}${kom(c.m ? `${liczba(c.gz / c.m, kosz ? 1 : 2)} – ${liczba(c.gs / c.m, kosz ? 1 : 2)}` : "–")}</tr>`; }).join("") + `</table></div>
      <p class="cicho male">Sezon ${t.sezon}/${String(t.sezon + 1).slice(2)} · ${t.meczow} meczów · miejsce zawsze według tabeli ogółem (${kosz ? "odsetek zwycięstw, różnica punktów" : "punkty, różnica goli, gole zdobyte"}; bez meczów bezpośrednich).${
        hokej ? ` ZD i PD: zwycięstwa i porażki po dogrywce lub karnych; ${t.pkt_zwyciestwo} pkt za zwycięstwo w regulaminowym czasie, 2 za ZD, 1 za PD.` : ""}${
        t.puchar ? " Puchar: tabela liczy wszystkie mecze sezonu, także z fazy pucharowej, więc po fazie ligowej różni się od oficjalnej." : ""}${
        t.stan_tabeli_startowej ? ` Tabela startowa z ${esc(t.stan_tabeli_startowej)} plus wpisane później wyniki.` : ""}${skrot}</p></div>`;
  };
  const pokazZakladke = async z => {
    stanStrony.zk = z;
    for (const k of ["typy", "mecze", "tabela"]) document.getElementById(`zk-${k}`).hidden = k !== z;
    document.querySelectorAll("#zk .zakladka").forEach(b => b.classList.toggle("tu", b.dataset.zk === z));
    if (z === "typy") return;
    const cel = document.getElementById(`zk-${z}`);
    if (!hist) {
      cel.innerHTML = `<p class="cicho">Wczytuję…</p>`;
      try { hist = await api(`/api/historia?${new URLSearchParams({ liga: m.liga, gosp: m.gospodarz, gosc: m.gosc })}`); }
      catch (e) { cel.innerHTML = `<div class="blad">${esc(e.message)}</div>`; return; }
      if (nr !== licznikWidokow) return;
    }
    (z === "mecze" ? rysujMecze : rysujTabele)();
  };
  document.getElementById("zk").addEventListener("click", e => { const b = e.target.closest("[data-zk]"); if (b) pokazZakladke(b.dataset.zk); });
  document.getElementById("zk-mecze").addEventListener("change", e => {
    const k = e.target.dataset.hist; if (!k) return;
    H[k] = k === "ile" ? +e.target.value : e.target.checked; rysujMecze();
  });
  document.getElementById("zk-tabela").addEventListener("click", e => { const b = e.target.closest("[data-hist-czesc]"); if (b) { H.czesc = b.dataset.histCzesc; rysujTabele(); } });
  pokazZakladke(stanStrony.zk);

  // obsługa: rynki zawodników
  const sekZ = document.getElementById("sek-zawodnicy");
  if (sekZ) sekZ.addEventListener("toggle", async () => {
    if (!sekZ.open || sekZ.dataset.wczytane) return;
    sekZ.dataset.wczytane = "1";
    const cel = document.getElementById("zawodnicy-tresc");
    try {
      const z = await api(`/api/zawodnicy?${parametry}`);
      if (!z.dostepne) { cel.innerHTML = `<p class="cicho">${esc(z.powod)}</p>`; return; }
      const kody = Object.keys(z.staty), skrot = { pkt: "Pkt", zb: "Zb", as: "As", "3pt": "3 pkt", pza: "P+Z+A" };
      let t = `<div class="uwaga">${esc(z.uwaga)}</div><p class="cicho male">Liczby to oczekiwana wartość w tym meczu (średnia zawodnika z sezonu, nowsze mecze ważą więcej, poprawiona o braki kolegów i prognozę punktów drużyny). Zawodnik potrzebuje ${z.min_meczow} meczów w sezonie i średnio ${liczba(z.min_minut, 0)} minut.</p>`;
      for (const d of z.druzyny) {
        t += `<h3>${esc(d.druzyna)}</h3><div class="przewin"><table><tr><th>Zawodnik</th><th class="num">Min</th>${kody.map(k => `<th class="num">${skrot[k]}</th>`).join("")}</tr>` +
          (d.zawodnicy.map(x => `<tr><td>${esc(x.zawodnik)}${x.status !== "gra" ? ` <span class="status ${KLASA_STATUSU[x.status] ?? ""}">${esc(x.status)}</span>` : x.dawno_nie_gral ? ` <span class="status">nie grał w 8 ostatnich meczach</span>` : ""}</td>
            <td class="num">${liczba(x.minuty, 0)}</td>${kody.map(k => `<td class="num">${x.staty ? liczba(x.staty[k].oczekiwane) : "–"}</td>`).join("")}</tr>`).join("") || `<tr><td colspan="7" class="cicho">Brak zawodników z wystarczającą liczbą meczów.</td></tr>`) + `</table></div>`;
      }
      const graja = z.druzyny.flatMap(d => d.zawodnicy.filter(x => x.staty).map(x => ({ ...x, druzyna: d.druzyna })));
      t += `<form class="formularz" id="f-zawodnik"><label>Zawodnik<select name="zawodnik">${graja.map(x => `<option value="${esc(x.id)}">${esc(x.zawodnik)} (${esc(x.druzyna)})</option>`).join("")}</select></label>
        <label class="waski">Statystyka<select name="stat">${kody.map(k => `<option value="${k}">${esc(z.staty[k])}</option>`).join("")}</select></label>
        <label class="waski">Linia<input name="linia" inputmode="decimal" required placeholder="np. 22,5"></label><button>Policz</button></form><div id="zawodnik-wynik"></div>
        <p class="cicho male">Typów zawodników nie da się jeszcze zapisać w dzienniku ani dodać do kuponu.</p>`;
      cel.innerHTML = t;
      const fz = document.getElementById("f-zawodnik"), podpowiedz = () => { const x = graja.find(g => g.id === fz.zawodnik.value); if (x) fz.linia.value = String(x.staty[fz.stat.value].linia).replace(".", ","); };
      fz.zawodnik.onchange = fz.stat.onchange = podpowiedz; podpowiedz();
      fz.onsubmit = async e => {
        e.preventDefault();
        const wyn = document.getElementById("zawodnik-wynik"), linia = naLiczbe(fz.linia.value);
        if (linia == null) { wyn.innerHTML = `<div class="blad">Wpisz linię jako liczbę, np. 22,5.</div>`; return; }
        const q = new URLSearchParams(parametry); q.set("zawodnik", fz.zawodnik.value); q.set("stat", fz.stat.value); q.set("linia", linia);
        try {
          const r = await api(`/api/zawodnik?${q}`), l = liczba(r.linia, 1).replace(/,0$/, "");
          wyn.innerHTML = `<table style="margin-top:8px"><tr class="typ"><td class="p" style="--ile:${(r.powyzej * 100).toFixed(1)}%">${proc(r.powyzej)}</td><td>${esc(r.zawodnik)}: ${esc(r.stat)} powyżej ${l}</td></tr>
            <tr class="typ"><td class="p" style="--ile:${(r.ponizej * 100).toFixed(1)}%">${proc(r.ponizej)}</td><td>${esc(r.zawodnik)}: ${esc(r.stat)} poniżej ${l}</td></tr></table>
            <p class="cicho male">Oczekiwana wartość ${liczba(r.oczekiwane)}${r.p_zwrot > 0.005 ? ` · dokładnie ${l} (zwrot): ${proc(r.p_zwrot)}` : ""}</p>`;
        } catch (err) { wyn.innerHTML = `<div class="blad">${esc(err.message)}</div>`; }
      };
    } catch (err) { cel.innerHTML = `<div class="blad">${esc(err.message)}</div>`; }
  });

  // obsługa: tryb live
  const para = s => { const x = String(s).trim().split(/[:\-–\s]+/).map(Number); return x.length === 2 && x.every(Number.isInteger) && x.every(v => v >= 0) ? x : null; };
  const przejdz = live => { const q = new URLSearchParams(parametry); if (live) q.set("live", live); else q.delete("live"); sessionStorage.setItem("otwarte", "sek-live"); location.hash = `#/mecz?${q}`; };
  document.getElementById("f-live").onsubmit = e => {
    e.preventDefault();
    const f = e.target, blad = document.getElementById("live-blad"), czas = naLiczbe(f.czas.value), wynik = para(f.wynik.value);
    const przed = f.przed.value.trim() ? para(f.przed.value) : [];
    const czesc = +f.czesc.value;
    if (czas == null || czas < 0 || !wynik || !przed) { blad.textContent = "Wpisz czas jako liczbę, a wyniki w postaci 1:0."; blad.hidden = false; return; }
    const minuta = m.dyscyplina === "pilka" ? Math.max(czas - (czesc === 2 ? 45 : 0), 0) : m.dyscyplina === "hokej" ? czas : Math.max(m.minut_czesci - czas, 0);
    if (m.dyscyplina === "pilka" && czesc === 1 && czas > 50) { blad.textContent = "W 1. połowie minuta meczu nie może być większa niż 45 plus doliczony czas."; blad.hidden = false; return; }
    przejdz([czesc, Math.round(minuta * 100) / 100, wynik[0], wynik[1], ...(czesc > 1 ? przed : [])].join(","));
  };
  const wyl = document.getElementById("live-wylacz");
  if (wyl) wyl.onclick = () => przejdz(null);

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
  const zc = document.getElementById("zrzut-czytaj");
  if (zc) zc.onclick = async () => {
    const cel = document.getElementById("zrzut-wynik"), plik = document.getElementById("zrzut-plik").files[0], tekst = document.getElementById("zrzut-tekst").value;
    if (!plik && !tekst.trim()) { cel.innerHTML = `<div class="blad">Wybierz plik ze zrzutem albo wklej tekst.</div>`; return; }
    cel.innerHTML = `<p class="cicho">Czytam…</p>`;
    try {
      const odp = await fetch(`/api/zrzut?${parametry}`, tekst.trim() ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tekst }) }
        : { method: "POST", headers: { "Content-Type": plik.type || "application/octet-stream" }, body: plik });
      const j = await odp.json();
      if (!odp.ok) throw new Error(j.blad || `Błąd serwera (${odp.status})`);
      const P = j.propozycje;
      cel.innerHTML = (P.length ? `<table>` + P.map((k, i) => `<tr><td style="width:30px"><input type="checkbox" data-prop="${i}" ${k.niepewny ? "" : "checked"}></td><td class="liczby"><b>${liczba(k.kurs, 2)}</b></td>
          <td>${esc(opisKursu(k))}<br><span class="cicho male">odczytane z: ${esc(k.zrodlo)}</span>${k.niepewny ? ` <span class="status niepewny">odczyt niepewny: brakowało przecinków, sprawdź kurs</span>` : ""}</td><td class="p">${k.typ ? proc(k.typ.p) : "?"}</td></tr>`).join("") + `</table>
          <p><button type="button" id="zrzut-zapisz">Zapisz zaznaczone kursy</button> <span class="cicho male">Sprawdź każdy wiersz z oryginałem: odczyt bywa błędny.</span></p>`
        : `<div class="uwaga">Nie rozpoznałem żadnego kursu. Wpisz kursy ręcznie formularzem wyżej.</div>`) +
        `<details><summary class="male cicho">Odczytany tekst</summary><pre>${esc(j.tekst)}</pre></details>`;
      const zz = document.getElementById("zrzut-zapisz");
      if (zz) zz.onclick = async () => {
        try {
          for (const el of cel.querySelectorAll("[data-prop]:checked")) { const k = P[+el.dataset.prop]; await api("/api/reczne/kurs", { mecz_id: m.mecz_id, rynek: k.rynek, strona: k.strona, linia: k.linia, kurs: k.kurs }); }
          sessionStorage.setItem("otwarte", "sek-kursy"); przelicz();
        } catch (err) { alert(err.message); }
      };
    } catch (err) { cel.innerHTML = `<div class="blad">${esc(err.message)}</div>`; }
  };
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
      <label>Liga<select name="liga">${[["pilka", "Piłka nożna"], ["hokej", "Hokej"], ["koszykowka", "Koszykówka"]].map(([k, n]) => {
        const lista = s.ligi.filter(l => l.dyscyplina === k);
        return lista.length ? `<optgroup label="${n}">${lista.map(l => `<option>${esc(l.liga)}</option>`).join("")}</optgroup>` : "";
      }).join("")}</select></label>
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

// ---------- kupon i cash-out ----------
const NAZWY_STANOW = { model: "liczy model", weszlo: "już wszedł", nie_weszlo: "nie wszedł", zwrot: "zwrot" };
async function widokKupon(nr) {
  biezacyMecz = null;
  const k = kuponStan();
  let h = `<h1>Kupon</h1>`;
  if (!k.pozycje.length) {
    widok.innerHTML = h + `<p class="cicho">Kupon jest pusty. Typ dodajesz przyciskiem K w widoku meczu. Policzę szansę, że wejdą wszystkie typy, wypłatę po podatku i wartość cash-outu, także gdy mecze już trwają.</p>`;
    return;
  }
  const pole = (n, opis, podp) => `<label class="waski">${opis}<input data-pole="${n}" inputmode="decimal" placeholder="${podp}" value="${k[n] == null ? "" : String(k[n]).replace(".", ",")}" autocomplete="off"></label>`;
  let w = null, blad = null;
  try {
    w = await api("/api/kupon", { pozycje: k.pozycje.map(z => ({ liga: z.liga, gosp: z.gosp, gosc: z.gosc, data: z.data, neutralny: z.neutralny, kod: z.kod, kurs: z.kurs || null, live: z.live || null, stan: z.stan || "model" })),
      stawka: k.stawka || null, kurs_laczny: k.kurs_laczny || null, oferta: k.oferta || null });
  } catch (e) { if (e instanceof TypeError) throw e; blad = e.message; }
  if (nr !== licznikWidokow) return;
  if (blad) h += `<div class="blad">${esc(blad)}</div>`;
  h += `<div class="karta">` + k.pozycje.map((z, i) => { const x = w && w.pozycje[i]; return `<div class="wpis">
      <div class="rzad"><b>${esc(z.mecz)}</b><span class="cicho male">${esc(z.liga)}${z.data ? " · " + esc(z.data) : ""}</span>
        <span class="w-prawo liczby"><b>${x ? (x.p == null ? "zwrot" : proc(x.p)) : "?"}</b></span></div>
      <div>${esc(z.nazwa)}${x && x.stan === "model" && x.p_zwrot > 0.005 ? ` <span class="cicho male">(zwrot ${proc(x.p_zwrot, 0)})</span>` : ""}</div>
      ${x && x.live ? `<div class="cicho male">live: ${esc(x.live)}</div>` : ""}
      <div class="rzad"><label class="waski" style="max-width:110px">Kurs<input data-kurs-poz="${i}" inputmode="decimal" placeholder="np. 1,85" value="${z.kurs ? String(z.kurs).replace(".", ",") : ""}"></label>
        <label style="max-width:160px">Stan typu<select data-stan-poz="${i}">${Object.entries(NAZWY_STANOW).map(([s, n]) => `<option value="${s}" ${(z.stan || "model") === s ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <button class="drugi maly w-prawo" data-usun-poz="${i}">Usuń</button></div></div>`; }).join("") + `</div>`;
  if (w) {
    h += `<details class="karta"><summary>Mecze już trwają? Podaj ich stan</summary>
      <p class="cicho male">Dla trwającego meczu wpisz część gry, minutę tej części (ile już minęło) i wynik. Typ z zakończonego meczu oznacz wyżej jako „już wszedł” albo „nie wszedł”.</p>` +
      w.mecze.map((mm, j) => { const zp = mm.zapis ? mm.zapis.split(",") : []; return `<form class="formularz" data-live-mecz="${j}"><b style="flex-basis:100%">${esc(mm.mecz)}${mm.live ? ` <span class="cicho male">${esc(mm.live)}</span>` : ""}</b>
        <label>Część gry<select name="czesc"><option value="">przed meczem</option>${mm.czesci.map((c, i) => `<option value="${i + 1}" ${zp[0] == i + 1 ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
        <label class="waski">Minuta tej części<input name="minuta" inputmode="decimal" placeholder="0–${liczba(mm.minut_czesci, 0)}" value="${zp[1] ?? ""}"></label>
        <label class="waski">Wynik<input name="wynik" placeholder="np. 1:0" value="${zp.length ? `${zp[2]}:${zp[3]}` : ""}"></label><button class="drugi">Ustaw</button></form>`; }).join("") + `</details>`;
  }
  h += `<div class="karta"><div class="formularz" style="margin-top:0">${pole("stawka", "Stawka (zł)", "np. 20")}${pole("kurs_laczny", "Kurs łączny", "z kuponu")}${pole("oferta", "Oferta cash-outu (zł)", "od bukmachera")}
      <button id="kupon-licz">Przelicz</button><button class="drugi" id="kupon-wyczysc">Wyczyść kupon</button></div>
    <p class="cicho male">Kurs łączny wpisz, gdy bukmacher podaje inny niż iloczyn kursów (tak jest przy kilku typach z jednego meczu). Bez niego liczę iloczyn kursów wpisanych przy typach.</p>`;
  if (w) {
    h += `<div class="wynik-kuponu"><p>Szansa, że wejdą wszystkie typy: <b>${proc(w.p)}</b>${w.p_nieprzegrany > w.p + 0.0005 ? ` <span class="cicho male">(kupon nie przegra, licząc zwroty: ${proc(w.p_nieprzegrany)})</span>` : ""}</p>`;
    const razem = w.mecze.filter(mm => mm.typow > 1);
    if (razem.length) h += `<p class="cicho male">Typy z jednego meczu zależą od siebie, więc liczę je razem: ` + razem.map(mm => `${esc(mm.mecz)} ${proc(mm.p_razem)} (zwykłe mnożenie szans dałoby ${proc(mm.iloczyn)})`).join("; ") + `.</p>`;
    if (w.mecze.length > 1) h += `<p class="cicho male">Różne mecze traktuję jak niezależne.</p>`;
    if (w.kurs) h += `<p>Kurs ${w.kurs_wpisany ? "wpisany" : "z iloczynu"}: <b>${liczba(w.kurs, 2)}</b>${w.wyplata ? ` · przy trafieniu wypłata <b>${zl(w.wyplata)}</b> po 12% podatku od stawki (${w.wyplata >= w.stawka ? "zysk" : "strata"} ${zl(Math.abs(w.wyplata - w.stawka))})` : " · wpisz stawkę, a policzę wypłatę"}</p>`;
    else h += `<p class="cicho male">Wpisz kursy przy typach albo kurs łączny, a policzę wypłatę i wartość cash-outu.</p>`;
    if (w.wartosc != null) h += `<h3>Cash-out</h3><p>Gdy zostawisz kupon, średnio wypłaci <b>${zl(w.wartosc)}</b> (szansa razy wypłata po podatku).` +
      (w.oferta ? ` Oferta bukmachera ${zl(w.oferta)} to <b>${proc(w.oferta_do_wartosci, 0)}</b> tej wartości.` : " Wpisz ofertę cash-outu, a porównam ją z tą wartością.") + `</p>
      <p class="cicho male">Cash-out daje pewną kwotę zamiast szansy ${proc(w.p)} na ${zl(w.wyplata)}. Poniżej 100% bukmacher płaci mniej, niż kupon jest średnio wart. Aplikacja nie podpowiada, co wybrać.</p>`;
    h += `</div>`;
  }
  h += `</div>`;
  widok.innerHTML = h;
  const zmien = f => { const kk = kuponStan(); f(kk); kuponZapisz(kk); trasa(); };
  const zbierz = kk => { widok.querySelectorAll("[data-pole]").forEach(el => kk[el.dataset.pole] = naLiczbe(el.value));
    widok.querySelectorAll("[data-kurs-poz]").forEach(el => { if (kk.pozycje[+el.dataset.kursPoz]) kk.pozycje[+el.dataset.kursPoz].kurs = naLiczbe(el.value); }); };
  document.getElementById("kupon-licz").onclick = () => zmien(zbierz);
  widok.querySelectorAll("[data-pole], [data-kurs-poz]").forEach(el => el.onchange = () => zmien(zbierz));
  document.getElementById("kupon-wyczysc").onclick = () => { if (confirm("Usunąć wszystkie typy z kuponu?")) zmien(kk => { kk.pozycje = []; kk.kurs_laczny = kk.oferta = null; }); };
  widok.querySelectorAll("[data-usun-poz]").forEach(b => b.onclick = () => zmien(kk => { zbierz(kk); kk.pozycje.splice(+b.dataset.usunPoz, 1); }));
  widok.querySelectorAll("[data-stan-poz]").forEach(s => s.onchange = () => zmien(kk => { zbierz(kk); kk.pozycje[+s.dataset.stanPoz].stan = s.value; }));
  widok.querySelectorAll("[data-live-mecz]").forEach(f => f.onsubmit = e => {
    e.preventDefault();
    const mm = w.mecze[+f.dataset.liveMecz], wynik = String(f.wynik.value).trim().split(/[:\-–\s]+/).map(Number), minuta = naLiczbe(f.minuta.value);
    let live = null;
    if (f.czesc.value) {
      if (minuta == null || minuta < 0 || wynik.length !== 2 || !wynik.every(v => Number.isInteger(v) && v >= 0)) { alert("Wpisz minutę jako liczbę, a wynik w postaci 1:0."); return; }
      live = [f.czesc.value, minuta, wynik[0], wynik[1]].join(",");
    }
    zmien(kk => { zbierz(kk); mm.indeksy.forEach(i => kk.pozycje[i].live = live); });
  });
}

// ---------- dane ----------
const NAZWY_DYSCYPLIN = { pilka: "piłka nożna", hokej: "hokej", koszykowka: "koszykówka" };
async function widokTabele(nr, parametry) {
  const s = await api("/api/stan");
  if (nr !== licznikWidokow) return;
  const wszystkie = s.ligi.filter(l => l.dyscyplina === "pilka" || l.wlasna);
  if (!wszystkie.length) { widok.innerHTML = `<p class="cicho">W bazie nie ma lig piłkarskich ani własnych lig hokejowych i koszykarskich.</p>`; return; }
  const q = new URLSearchParams(parametry);
  const dyscypliny = ["pilka", "hokej", "koszykowka"].filter(d => wszystkie.some(l => l.dyscyplina === d));
  const wybrana = wszystkie.find(l => l.liga === q.get("liga"));
  const dysc = wybrana ? wybrana.dyscyplina : dyscypliny.includes(q.get("dysc")) ? q.get("dysc") : dyscypliny[0];
  const kosz = dysc === "koszykowka", hokej = dysc === "hokej";
  const ligi = wszystkie.filter(l => l.dyscyplina === dysc);
  const liga = ligi.some(l => l.liga === q.get("liga")) ? q.get("liga") : (ligi.find(l => l.wlasna) || ligi[0]).liga;
  const czesc = ["razem", "dom", "wyj"].includes(q.get("czesc")) ? q.get("czesc") : "razem";
  const t = await api(`/api/tabela?liga=${encodeURIComponent(liga)}`);
  if (nr !== licznikWidokow) return;
  const idz = (l, c) => { location.hash = `#/tabele?${new URLSearchParams({ liga: l, czesc: c })}`; };
  const linkMeczu = m => `#/mecz?${new URLSearchParams({ liga, gosp: m.gospodarz, gosc: m.gosc, data: m.data })}`;
  let h = `<h1>Tabele</h1>` + (dyscypliny.length > 1 ? `<div class="zetony">` + dyscypliny.map(d =>
      `<button class="zeton ${d === dysc ? "tu" : ""}" data-dysc="${d}">${NAZWY_DYSCYPLIN[d][0].toUpperCase() + NAZWY_DYSCYPLIN[d].slice(1)}</button>`).join("") + `</div>` : "") +
    `<div class="zetony">` + ligi.map(l => `<button class="zeton ${l.liga === liga ? "tu" : ""}" data-liga="${esc(l.liga)}">${esc(l.liga)}${l.wlasna ? " ·" : ""}</button>`).join("") + `</div>
    <div class="karta"><div class="zetony" style="margin-top:0">` + [["razem", "Ogółem"], ["dom", "U siebie"], ["wyj", "Na wyjeździe"]].map(([k, n]) =>
      `<button class="zeton ${k === czesc ? "tu" : ""}" data-czesc="${k}">${n}</button>`).join("") + `</div>
    <div class="przewin"><table>` + (kosz ? `<tr><th>#</th><th>Drużyna</th><th>M</th><th>Z</th><th>P</th><th>Punkty</th><th>+/−</th><th>% zw.</th></tr>` +
    t.druzyny.map((d, i) => { const c = d[czesc]; return `<tr><td class="liczby">${i + 1}</td><td><b>${esc(d.druzyna)}</b></td>
      <td class="liczby">${c.m}</td><td class="liczby">${c.z}</td><td class="liczby">${c.p}</td>
      <td class="liczby">${c.gz}:${c.gs}</td><td class="liczby">${zeZnakiem(c.gz - c.gs, 0)}</td><td class="liczby"><b>${c.m ? proc(c.z / c.m) : "–"}</b></td></tr>`; }).join("") + `</table></div>
    <p class="cicho male">Sezon ${t.sezon}/${String(t.sezon + 1).slice(2)} · liczy się wynik końcowy, z dogrywką · kolejność zawsze według tabeli ogółem (odsetek zwycięstw, różnica punktów; bez meczów bezpośrednich) · ${t.meczow} meczów · czas gry ${t.minuty} minut.</p></div>`
    : hokej ? `<tr><th>#</th><th>Drużyna</th><th>M</th><th>Z</th><th>ZD</th><th>PD</th><th>P</th><th>Gole</th><th>+/−</th><th>Pkt</th></tr>` +
    t.druzyny.map((d, i) => { const c = d[czesc]; return `<tr><td class="liczby">${i + 1}</td><td><b>${esc(d.druzyna)}</b></td>
      <td class="liczby">${c.m}</td><td class="liczby">${c.z}</td><td class="liczby">${c.zd}</td><td class="liczby">${c.pd}</td><td class="liczby">${c.p}</td>
      <td class="liczby">${c.gz}:${c.gs}</td><td class="liczby">${zeZnakiem(c.gz - c.gs, 0)}</td><td class="liczby"><b>${c.pkt}</b></td></tr>`; }).join("") + `</table></div>
    <p class="cicho male">Sezon ${t.sezon}/${String(t.sezon + 1).slice(2)} · ZD i PD: zwycięstwa i porażki po dogrywce lub karnych · punkty: ${t.pkt_zwyciestwo} za zwycięstwo w regulaminowym czasie, 2 za ZD, 1 za PD
      (inną punktację ustawia się w config.toml, [tabele]) · gole z wyniku końcowego · kolejność zawsze według tabeli ogółem (punkty, różnica goli, gole zdobyte; bez meczów bezpośrednich) · ${t.meczow} meczów.</p></div>`
    : `<tr><th>#</th><th>Drużyna</th><th>M</th><th>Z</th><th>R</th><th>P</th><th>Gole</th><th>+/−</th><th>Pkt</th></tr>` +
    t.druzyny.map((d, i) => { const c = d[czesc]; return `<tr><td class="liczby">${i + 1}</td><td><b>${esc(d.druzyna)}</b></td>
      <td class="liczby">${c.m}</td><td class="liczby">${c.z}</td><td class="liczby">${c.r}</td><td class="liczby">${c.p}</td>
      <td class="liczby">${c.gz}:${c.gs}</td><td class="liczby">${zeZnakiem(c.gz - c.gs, 0)}</td><td class="liczby"><b>${c.pkt}</b></td></tr>`; }).join("") + `</table></div>
    <p class="cicho male">Sezon ${t.sezon}/${String(t.sezon + 1).slice(2)} · kolejność zawsze według tabeli ogółem (punkty, różnica goli, gole zdobyte; bez meczów bezpośrednich)${
      t.stan_tabeli_startowej ? ` · tabela startowa z ${esc(t.stan_tabeli_startowej)} plus ${t.wynikow_po_starcie} wpisanych później wyników` : ` · ${t.meczow} meczów`}.</p></div>`);
  if (t.wlasna) {
    h += `<div class="karta"><h2>Mecze czekające na wynik (${t.do_wpisania.length})</h2>` + (t.do_wpisania.length ? `<div class="przewin"><table>` + t.do_wpisania.map(m => `<tr>
        <td class="liczby male">${esc(m.data)}</td><td><a href="${linkMeczu(m)}">${esc(m.gospodarz)} – ${esc(m.gosc)}</a></td>
        <td><form class="f-wynik" data-id="${esc(m.id)}" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
          ${kosz ? `<input name="wynik" placeholder="wynik 88:81" size="9" autocomplete="off" required>
          <input name="kwarty" placeholder="kwarty 20:18 25:22 19:24 24:17" size="28" autocomplete="off"> <input name="po4" placeholder="po 4 kwartach 80:80" size="17" autocomplete="off">`
          : hokej ? `<input name="wynik" placeholder="wynik 3:2" size="7" autocomplete="off" required>
          <select name="zakonczenie" aria-label="Zakończenie meczu"><option value="REG">w regulaminowym czasie</option><option value="OT">po dogrywce</option><option value="SO">po karnych</option></select>`
          : `<input name="wynik" placeholder="wynik 2:1" size="7" autocomplete="off" required> <input name="polowa" placeholder="do przerwy 1:0" size="12" autocomplete="off">`}
          <button>Zapisz</button> <button type="button" class="drugi" data-usun="${esc(m.id)}" data-opis="${esc(`${m.data} ${m.gospodarz} – ${m.gosc}`)}">Usuń</button></form></td></tr>`).join("") + `</table></div>` + (kosz
        ? `<p class="cicho male">Wynik to wynik końcowy, z dogrywką. Kwarty nie są wymagane; mecz z dogrywką wymaga albo kwart (dogrywki dopisz na końcu), albo wyniku po 4 kwartach.
            Typy na połowy i kwarty pojawią się, gdy liga ma co najmniej 100 meczów z kwartami (teraz ${t.z_kwartami}).</p>`
        : hokej ? `<p class="cicho male">Wynik to wynik końcowy. Po dogrywce albo karnych wybierz zakończenie; różnica musi wtedy wynosić jedną bramkę (zwycięstwo w karnych liczy się jako jeden gol).
            Wyniku tercji się nie wpisuje, więc własna liga nie ma typów na tercje.</p>`
        : `<p class="cicho male">Wynik do przerwy nie jest wymagany. Typy na połowy pojawią się, gdy liga ma co najmniej 30 meczów z wynikiem do przerwy.</p>`)
      : `<p class="cicho">Nie ma meczów do uzupełnienia. W terminarzu jest ${t.nadchodzace} przyszłych meczów.</p>`) + `<div class="blad" id="wynik-blad" hidden></div></div>`;
    const opcje = `<option value="">wybierz</option>` + t.druzyny_ligi.map(d => `<option>${esc(d)}</option>`).join("") + `<option value="\__nowa__">nowa drużyna…</option>`;
    h += `<details class="karta"><summary>Dodaj mecz spoza terminarza</summary>
        <form id="f-mecz" class="rzad" style="display:flex;gap:6px;align-items:end;flex-wrap:wrap;margin-top:8px">
          <label class="waski">Data<input name="data" type="date" required value="${new Date().toLocaleDateString("sv-SE")}"></label>
          <label class="waski">Godzina<input name="godzina" type="time"></label>
          <label>Gospodarz<select name="gospodarz" required>${opcje}</select><input name="gospodarz_nowa" placeholder="nazwa nowej drużyny" autocomplete="off" hidden></label>
          <label>Gość<select name="gosc" required>${opcje}</select><input name="gosc_nowa" placeholder="nazwa nowej drużyny" autocomplete="off" hidden></label><button>Dodaj</button></form>
        <div class="blad" id="mecz-blad" hidden></div>
        <p class="cicho male">Mecz z dzisiejszą albo wcześniejszą datą trafia od razu na listę czekających na wynik, późniejszy do terminarza. Godzina nie jest wymagana (czas polski).
          Nową drużynę dodajesz, wybierając z listy „nowa drużyna…” i wpisując nazwę: pojawi się w lidze razem z tym meczem. Dopóki nie ma żadnego wyniku, jej meczów nie da się policzyć (model jej nie zna), a przy kilku pierwszych wynikach procenty są niepewne i widok meczu o tym ostrzega. Wczytanie terminarza z pliku zastępuje cały terminarz, razem z meczami dopisanymi tutaj.</p></details>`;
    if (t.przyszle.length) h += `<details class="karta"><summary>Przyszłe mecze w terminarzu (${t.przyszle.length})</summary><div class="przewin"><table>` + t.przyszle.map(m => `<tr>
        <td class="liczby male">${esc(m.data)}</td><td><a href="${linkMeczu(m)}">${esc(m.gospodarz)} – ${esc(m.gosc)}</a></td>
        <td><button class="drugi" data-usun="${esc(m.id)}" data-opis="${esc(`${m.data} ${m.gospodarz} – ${m.gosc}`)}">Usuń</button></td></tr>`).join("") + `</table></div></details>`;
    if (t.wpisane.length) h += `<details class="karta"><summary>Ostatnio wpisane wyniki (${t.wpisane.length})</summary><div class="przewin"><table>` + t.wpisane.map(m => {
        const og = m.okresy_g ? JSON.parse(m.okresy_g) : null, oa = m.okresy_a ? JSON.parse(m.okresy_a) : null;
        const pol = kosz ? ` <span class="cicho male">${m.zakonczenie === "OT" ? `po dogrywce (${m.reg_g}:${m.reg_a})` : ""}${og ? ` (${og.map((x, i) => `${x}:${oa[i]}`).join(", ")})` : ""}</span>`
          : hokej ? (m.zakonczenie !== "REG" ? ` <span class="cicho male">${m.zakonczenie === "SO" ? "po karnych" : "po dogrywce"}</span>` : "")
          : og ? ` <span class="cicho male">(${og[0]}:${oa[0]})</span>` : "";
        return `<tr><td class="liczby male">${esc(m.data)}</td><td>${esc(m.gospodarz)} – ${esc(m.gosc)}</td><td class="liczby"><b>${kosz || hokej ? `${m.pkt_g}:${m.pkt_a}` : `${m.reg_g}:${m.reg_a}`}</b>${pol}</td>
          <td><button class="drugi" data-cofnij="${esc(m.id)}">Cofnij</button></td></tr>`; }).join("") + `</table></div>
        <p class="cicho male">Cofnięty mecz wraca na listę czekających, gdzie można wpisać poprawny wynik.</p></details>`;
    h += `<details class="karta"><summary>Usuń tę ligę</summary>
        <p class="cicho male">Usuwa całą ligę ${esc(liga)}: tabelę startową, wszystkie wpisane wyniki i terminarz. Tego nie da się cofnąć. Typy zapisane w dzienniku zostają.</p>
        <button class="drugi" id="usun-lige">Usuń ligę ${esc(liga)}</button></details>`;
  }
  const pole = (nazwa, opis) => `<label style="margin-top:10px">${opis}
      <textarea name="${nazwa}" rows="5" style="width:100%;font-family:monospace;font-size:.8rem" spellcheck="false" autocomplete="off"></textarea></label>
      <input type="file" data-do="${nazwa}" accept=".csv,.txt,text/plain" aria-label="Wczytaj z pliku: ${nazwa}">` + (nazwa === "tabela" ? "" : `
      <details style="margin-top:6px"><summary class="male">Odczytaj ${nazwa} ze zdjęcia albo z tekstu skopiowanego ze strony</summary>
        <div style="display:flex;gap:6px;align-items:end;flex-wrap:wrap;margin-top:6px">
          <label>Zdjęcie albo zrzut ekranu<input type="file" accept="image/*" data-mzdjecie="${nazwa}"></label>
          <label style="flex:1 1 200px">albo tekst<textarea data-mtekst="${nazwa}" rows="1" style="width:100%" autocomplete="off"></textarea></label>
          <label class="waski" style="flex:0 1 190px">Układ<select data-muklad="${nazwa}"><option value="jeden">mecz w jednym wierszu</option><option value="dwa">drużyna pod drużyną</option><option value="srodek">data między drużynami</option></select></label>
          <button type="button" class="drugi" data-mczytaj="${nazwa}">Odczytaj</button></div>
        <p class="cicho male">Układ „drużyna pod drużyną”: gospodarz w jednym wierszu, gość w następnym${nazwa === "wyniki" ? ", wynik zaraz po nazwie (np. „Unia 2” i pod spodem „Orzeł 1”)" : ""}. Układ „mecz w jednym wierszu”: np. ${nazwa === "wyniki" ? "„28.11.2026 Unia - Orzeł 2:1 (1:0)” albo „Unia 2:1 Orzeł”" : "„12.12.2026 18:30 Orzeł - Unia”"}; data może stać w osobnym wierszu nad meczami. Układ „data między drużynami”: gospodarz, pod nim wiersz z datą i godziną, pod nim gość (strony z wynikami na żywo).
          Odczyt dopisuje wiersze do pola wyżej i niczego nie zapisuje. Kolejne zdjęcia (następne kolejki) odczytuj po jednym.</p>
        <div data-mwynik="${nazwa}" class="male" style="white-space:pre-wrap"></div></details>`);
  h += `<details class="karta" id="nowa-liga"><summary>Załóż nową ligę</summary>
      <form id="f-liga"><div style="display:flex;gap:6px;align-items:end;flex-wrap:wrap;margin-top:8px">
        <label>Nazwa ligi<input name="liga" required autocomplete="off" placeholder="np. IV liga, grupa 2"></label>
        <label class="waski">Dyscyplina<select name="dyscyplina"><option value="pilka">piłka nożna</option><option value="hokej">hokej</option><option value="koszykowka">koszykówka</option></select></label>
        <label class="waski" data-tylko="koszykowka" hidden>Czas gry<select name="minuty"><option value="40">40 minut</option><option value="48">48 minut</option></select></label></div>
        <div data-tylko="pilka hokej"><div class="karta" style="margin-top:10px"><b>Tabela ze zdjęcia</b>
            <p class="cicho male">Potrzebne są dwie z trzech tabel: u siebie, na wyjeździe, ogółem (z samej tabeli ogólnej podziału nie da się odtworzyć; gdy podasz ogólną i jedną z pozostałych, trzecią policzę z różnicy). Wybierz zdjęcie albo zrzut ekranu każdej z nich,
              albo wklej tekst skopiowany ze strony. Hokej: tabela z kolumnami mecze, zwycięstwa, zwycięstwa po dogrywce lub karnych, takie porażki, porażki, bramki. Odczyt wypełni pole tabeli niżej i niczego nie zapisuje: porównaj każdy wiersz z oryginałem, popraw nazwy i liczby, dopiero potem załóż ligę.</p>
            ${[["dom", "u siebie"], ["wyj", "na wyjeździe"], ["razem", "ogółem"]].map(([k, n]) => `<div style="display:flex;gap:6px;align-items:end;flex-wrap:wrap;margin-top:6px">
              <label>Tabela ${n}: zdjęcie<input type="file" accept="image/*" data-zdjecie="${k}"></label>
              <label style="flex:1 1 200px">albo tekst<textarea data-tekst="${k}" rows="1" style="width:100%" autocomplete="off"></textarea></label>
              <button type="button" class="drugi" data-czytaj="${k}">Odczytaj</button></div>`).join("")}
            <div id="zdjecie-wynik" class="male" style="white-space:pre-wrap;margin-top:8px"></div></div>
          ${pole("tabela", "Tabela u siebie i na wyjeździe (piłka i hokej; zamiast listy wyników albo razem z wynikami późniejszymi niż tabela)")}
          <label class="waski" style="margin-top:6px;max-width:180px">Tabela aktualna na dzień<input name="stan" type="date"></label></div>
        ${pole("wyniki", "Rozegrane mecze z wynikami")}
        ${pole("terminarz", "Terminarz meczów, które jeszcze nie mają wyniku")}
        <div style="margin-top:10px"><button>Załóż ligę</button></div></form>
      <div class="blad" id="liga-blad" style="white-space:pre-wrap" hidden></div>
      <p class="cicho male" id="liga-opis"></p></details>`;
  widok.innerHTML = h;
  const WZORY = {
    tabela: { pilka: "druzyna;m_dom;z_dom;r_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;r_wyj;p_wyj;gz_wyj;gs_wyj\nUnia;8;5;2;1;14;6;7;3;1;3;9;10",
              hokej: "druzyna;m_dom;z_dom;zd_dom;pd_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;zd_wyj;pd_wyj;p_wyj;gz_wyj;gs_wyj\nUnia;13;8;2;0;3;59;34;12;9;0;1;2;38;24", koszykowka: "" },
    wyniki: { pilka: "data;gospodarz;gosc;wynik;polowa\n2026-11-28;Unia;Orzeł;2:1;1:0", hokej: "data;gospodarz;gosc;wynik;zakonczenie\n2026-11-28;Unia;Orzeł;3:2;OT",
              koszykowka: "data;gospodarz;gosc;wynik;kwarty;po4\n2026-11-28;Unia;Orzeł;88:81;20:18 25:22 19:24 24:17;" },
    terminarz: "data;godzina;gospodarz;gosc\n2026-12-12;18:30;Orzeł;Unia" };
  const OPISY = {
    pilka: "Pierwszy wiersz każdego pola to nagłówek z nazwami kolumn (wzór widać w pustym polu); kolumny dzieli średnik, przecinek albo tabulator. Tabela: mecze, zwycięstwa, remisy, porażki, gole zdobyte i stracone, osobno u siebie (dom) i na wyjeździe (wyj). W wynikach kolumna polowa (wynik do przerwy) nie jest wymagana.",
    hokej: "Pierwszy wiersz każdego pola to nagłówek z nazwami kolumn (wzór widać w pustym polu); kolumny dzieli średnik, przecinek albo tabulator. Wynik to wynik końcowy; zakonczenie: REG, OT (dogrywka) albo SO (karne), puste oznacza REG. Tabela: mecze, zwycięstwa w 60 minut (z), zwycięstwa po dogrywce lub karnych (zd), takie porażki (pd), porażki w 60 minut (p), bramki zdobyte i stracone tak jak w tabeli ligi, osobno u siebie (dom) i na wyjeździe (wyj). Bramki z dogrywek i za karne aplikacja odejmuje sama. Przy starcie z tabeli model nie wie, kto wygrywa dogrywki (liczy 50/50), i nie liczy typów na tercje.",
    koszykowka: "Pierwszy wiersz każdego pola to nagłówek z nazwami kolumn (wzór widać w pustym polu); kolumny dzieli średnik, przecinek albo tabulator. Wynik to wynik końcowy, z dogrywką. Kolumna kwarty nie jest wymagana; mecz z dogrywką wymaga kwart (dogrywki na końcu) albo kolumny po4 z wynikiem po 4 kwartach. Start z samej tabeli w koszykówce nie działa." };
  const fl = document.getElementById("f-liga");
  const ustawLige = () => {
    const d = fl.dyscyplina.value;
    fl.querySelectorAll("[data-tylko]").forEach(x => x.style.display = x.dataset.tylko.split(" ").includes(d) ? "" : "none");
    fl.tabela.placeholder = WZORY.tabela[d]; fl.wyniki.placeholder = WZORY.wyniki[d]; fl.terminarz.placeholder = WZORY.terminarz;
    document.getElementById("liga-opis").textContent = OPISY[d] + " Godzina w terminarzu nie jest wymagana. Data: RRRR-MM-DD albo DD.MM.RRRR. Przy jakimkolwiek błędzie nic się nie zapisuje, a lista błędów pokaże, co poprawić.";
  };
  fl.dyscyplina.onchange = ustawLige; ustawLige();
  const odczyt = {}, kluczNazwy = n => n.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  const zlozTabele = () => {
    const el = document.getElementById("zdjecie-wynik"), uwagi = [], d = fl.dyscyplina.value;
    const POLA = d === "hokej" ? ["m", "z", "zd", "pd", "p", "gz", "gs"] : ["m", "z", "r", "p", "gz", "gs"];
    const NAZWY = [["dom", "u siebie"], ["wyj", "na wyjeździe"], ["razem", "ogółem"]];
    for (const [k] of NAZWY) if (odczyt[k] && odczyt[k].dysc !== d) delete odczyt[k];      // odczyt z innej dyscypliny ma inne kolumny
    for (const [k, n] of NAZWY) if (odczyt[k]) {
      uwagi.push(`Tabela ${n}: odczytane drużyny: ${odczyt[k].wiersze.length}.` + (odczyt[k].nieodczytane.length
        ? ` Wiersze, których nie umiem odczytać (dopisz je ręcznie):\n` + odczyt[k].nieodczytane.map(x => `   ${x}`).join("\n") : ""));
      if (!odczyt[k].wiersze.length) uwagi.push(`Surowy odczyt (${n}):\n${odczyt[k].tekst.trim() || "(pusty)"}`);
    }
    const odleglosc = (a, b) => { let p = [...Array(b.length + 1).keys()];
      for (let i = 1; i <= a.length; i++) { const n = [i]; for (let j = 1; j <= b.length; j++) n[j] = Math.min(p[j] + 1, n[j - 1] + 1, p[j - 1] + (a[i - 1] !== b[j - 1])); p = n; }
      return p[b.length]; };
    const podobne = [];
    // pary wierszy dwóch tabel: najpierw nazwy identyczne, potem bardzo podobne (odczyt myli pojedyncze litery)
    const paruj = (A, B) => {
      const wolne = new Map(B.map(w => [kluczNazwy(w.druzyna), w])), pary = new Map();
      for (const a of A) { const k = kluczNazwy(a.druzyna); if (wolne.has(k)) { pary.set(a, wolne.get(k)); wolne.delete(k); } }
      for (const a of A) if (!pary.has(a)) {
        const k = kluczNazwy(a.druzyna), kand = [...wolne.keys()].map(x => [odleglosc(k, x) / Math.max(k.length, x.length), x]).sort((x, y) => x[0] - y[0]);
        if (kand.length && kand[0][0] <= 0.25 && (kand.length < 2 || kand[1][0] > kand[0][0] + 0.1)) {
          const w = wolne.get(kand[0][1]); pary.set(a, w); wolne.delete(kand[0][1]); podobne.push(`${a.druzyna} = ${w.druzyna}`); }
      }
      return [pary, [...wolne.values()]];
    };
    let dom = odczyt.dom && odczyt.dom.wiersze, wyj = odczyt.wyj && odczyt.wyj.wiersze;
    const bez = [];
    if (odczyt.razem && !!dom !== !!wyj) {       // tabela ogólna i jedna z pozostałych: brakująca to różnica
      const znana = dom || wyj, [pary, reszta] = paruj(znana, odczyt.razem.wiersze), brak = [], ujemne = [];
      for (const z of znana) {
        const r = pary.get(z);
        if (!r) { bez.push(`${z.druzyna} (nie ma jej w tabeli ogólnej)`); continue; }
        const w = { druzyna: z.druzyna };
        for (const k of POLA) w[k] = r[k] - z[k];
        if (POLA.some(k => w[k] < 0)) ujemne.push(z.druzyna); else brak.push(w);
      }
      for (const r of reszta) bez.push(`${r.druzyna} (tylko w tabeli ogólnej)`);
      if (dom) wyj = brak; else dom = brak;
      uwagi.push(`Tabela ${odczyt.dom ? "na wyjeździe" : "u siebie"} policzona jako różnica: ogółem minus ${odczyt.dom ? "u siebie" : "na wyjeździe"}.`
        + (ujemne.length ? ` Liczby się nie zgadzają (wyszła wartość ujemna), sprawdź i dopisz ręcznie: ${ujemne.join(", ")}.` : ""));
    }
    if (dom && wyj) {
      const [pary, reszta] = paruj(dom, wyj), linie = [];
      for (const a of dom) {
        const w = pary.get(a);
        if (!w) { bez.push(`${a.druzyna} (tylko u siebie)`); continue; }
        linie.push([a.druzyna, ...POLA.map(k => a[k]), ...POLA.map(k => w[k])].join(";"));
      }
      for (const w of reszta) bez.push(`${w.druzyna} (tylko na wyjeździe)`);
      fl.tabela.value = ["druzyna", ...POLA.map(k => `${k}_dom`), ...POLA.map(k => `${k}_wyj`)].join(";") + "\n" + linie.join("\n");
      uwagi.push(`Pole tabeli wypełnione: ${linie.length} drużyn.` + (podobne.length ? ` Połączone mimo różnicy w odczytanej nazwie (sprawdź, czy to ta sama drużyna): ${podobne.join("; ")}.` : "") + (bez.length ? ` Bez pary w drugiej tabeli (inna nazwa w odczycie albo brak wiersza), dopisz ręcznie: ${bez.join(", ")}.` : "")
        + ` Sprawdź każdy wiersz z oryginałem: odczyt bywa błędny${s.tesseract ? ", a polskie litery mogą wyjść bez ogonków" : ""}.`);
    } else uwagi.push("Odczytaj jeszcze drugą tabelę: pole tabeli wypełnię, gdy będą dwie z trzech.");
    el.textContent = uwagi.join("\n");
  };
  fl.querySelectorAll("[data-mczytaj]").forEach(b => b.onclick = async () => {
    const k = b.dataset.mczytaj, wyb = fl.querySelector(`[data-mzdjecie="${k}"]`), wkl = fl.querySelector(`[data-mtekst="${k}"]`), el = fl.querySelector(`[data-mwynik="${k}"]`);
    const plik = wyb.files[0], tekst = wkl.value;
    if (!plik && !tekst.trim()) { el.textContent = "Wybierz zdjęcie albo wklej tekst."; return; }
    b.disabled = true; el.textContent = "Czytam…";
    try {
      const odp = await fetch(`/api/mecze-ze-zdjecia?${new URLSearchParams({ rodzaj: k, dyscyplina: fl.dyscyplina.value, uklad: fl.querySelector(`[data-muklad="${k}"]`).value })}`,
        tekst.trim() ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tekst }) }
        : { method: "POST", headers: { "Content-Type": plik.type || "application/octet-stream" }, body: plik });
      const j = await odp.json();
      if (!odp.ok) throw new Error(j.blad || `Błąd serwera (${odp.status})`);
      if (j.wiersze) {
        const jest = fl[k].value.trim(), nowe = j.csv.split("\n").slice(1);
        if (jest && jest.split("\n")[0].trim() === j.naglowek) { const mam = new Set(jest.split("\n")); fl[k].value = jest + "\n" + nowe.filter(x => !mam.has(x)).join("\n"); }
        else if (!jest || confirm("Pole ma już dane w innym układzie kolumn. Zastąpić je odczytem?")) fl[k].value = j.csv;
        wyb.value = ""; wkl.value = "";
      }
      const dr = Object.entries(j.druzyny);
      el.textContent = [`Odczytane mecze: ${j.wiersze}.` + (dr.length ? ` Drużyny w tym odczycie (${dr.length}): ${dr.map(([n, ile]) => `${n} (${ile})`).join(", ")}. Sprawdź, czy liczba drużyn się zgadza: literówka w nazwie tworzy osobną drużynę.` : ""),
        (() => { const w = fl[k].value.trim().split("\n").slice(1).map(x => x.split(";")).filter(x => x.length > 3), i = k === "terminarz" ? 2 : 1;
          return w.length ? `W całym polu po tym odczycie: meczów ${w.length}, drużyn ${new Set(w.flatMap(x => [x[i], x[i + 1]])).size}.` : ""; })(),
        ...j.uwagi, j.nieodczytane.length ? "Wiersze, których nie umiem odczytać (dopisz je ręcznie):\n" + j.nieodczytane.map(x => `   ${x}`).join("\n") : "",
        j.wiersze ? "Porównaj każdy wiersz w polu z oryginałem: odczyt bywa błędny." : `Surowy odczyt:\n${j.tekst.trim() || "(pusty)"}`].filter(Boolean).join("\n");
    } catch (err) { el.textContent = err.message; }
    b.disabled = false;
  });
  fl.querySelectorAll("[data-czytaj]").forEach(b => b.onclick = async () => {
    const k = b.dataset.czytaj, plik = fl.querySelector(`[data-zdjecie="${k}"]`).files[0], tekst = fl.querySelector(`[data-tekst="${k}"]`).value, el = document.getElementById("zdjecie-wynik");
    if (!plik && !tekst.trim()) { el.textContent = "Wybierz zdjęcie tabeli albo wklej jej tekst."; return; }
    b.disabled = true;
    try {
      const odp = await fetch(`/api/tabela-ze-zdjecia?dyscyplina=${fl.dyscyplina.value}`, tekst.trim() ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tekst }) }
        : { method: "POST", headers: { "Content-Type": plik.type || "application/octet-stream" }, body: plik });
      const j = await odp.json();
      if (!odp.ok) throw new Error(j.blad || `Błąd serwera (${odp.status})`);
      odczyt[k] = { ...j, dysc: fl.dyscyplina.value }; zlozTabele();
    } catch (err) { el.textContent = err.message; }
    b.disabled = false;
  });
  fl.querySelectorAll("input[type=file]").forEach(p => p.onchange = async () => { if (p.files[0]) fl[p.dataset.do].value = await p.files[0].text(); });
  fl.onsubmit = async e => {
    e.preventDefault();
    const el = document.getElementById("liga-blad"), d = fl.dyscyplina.value;
    try {
      const w = await api("/api/liga-wlasna", { liga: fl.liga.value, dyscyplina: d, minuty: +fl.minuty.value, tabela: d !== "koszykowka" ? fl.tabela.value : "",
        stan: d !== "koszykowka" ? fl.stan.value : "", wyniki: fl.wyniki.value, terminarz: fl.terminarz.value });
      alert(`Założono ligę ${w.liga}: drużyn ${w.druzyny}, wierszy tabeli ${w.tabela}, wyników ${w.wyniki}, meczów w terminarzu ${w.terminarz}.`);
      const cel = `#/tabele?${new URLSearchParams({ liga: w.liga, czesc: "razem" })}`;
      if (location.hash === cel) trasa(); else location.hash = cel;
    } catch (err) { el.textContent = err.message; el.hidden = false; }
  };
  const ul = document.getElementById("usun-lige");
  if (ul) ul.onclick = async () => {
    if (prompt(`Usunąć całą ligę ${liga} razem z wynikami i terminarzem? Tego nie da się cofnąć. Żeby potwierdzić, wpisz nazwę ligi:`) !== liga) return;
    try { await api("/api/liga-wlasna", { liga, usun: true }); location.hash = "#/tabele"; trasa(); } catch (err) { alert(err.message); }
  };
  widok.querySelectorAll("[data-dysc]").forEach(b => b.onclick = () => { location.hash = `#/tabele?${new URLSearchParams({ dysc: b.dataset.dysc })}`; });
  widok.querySelectorAll("[data-liga]").forEach(b => b.onclick = () => idz(b.dataset.liga, czesc));
  widok.querySelectorAll("[data-czesc]").forEach(b => b.onclick = () => idz(liga, b.dataset.czesc));
  const blad = e => { const el = document.getElementById("wynik-blad"); if (el) { el.textContent = e.message; el.hidden = false; } else alert(e.message); };
  widok.querySelectorAll(".f-wynik").forEach(f => f.onsubmit = async e => {
    e.preventDefault();
    try { await api("/api/wynik", { mecz_id: f.dataset.id, wynik: f.wynik.value, polowa: f.polowa ? f.polowa.value || null : null,
      kwarty: f.kwarty ? f.kwarty.value || null : null, po4: f.po4 ? f.po4.value || null : null, zakonczenie: f.zakonczenie ? f.zakonczenie.value : null }); trasa(); } catch (err) { blad(err); }
  });
  const fm = document.getElementById("f-mecz");
  if (fm) ["gospodarz", "gosc"].forEach(k => fm[k].onchange = () => { fm[k + "_nowa"].hidden = fm[k].value !== "\__nowa__"; if (!fm[k + "_nowa"].hidden) fm[k + "_nowa"].focus(); });
  if (fm) fm.onsubmit = async e => {
    e.preventDefault();
    const el = document.getElementById("mecz-blad");
    const nowe = [], nazwa = k => { if (fm[k].value !== "\__nowa__") return fm[k].value; const n = fm[k + "_nowa"].value.trim().replace(/\s+/g, " "); nowe.push(n); return n; };
    const gospodarz = nazwa("gospodarz"), gosc = nazwa("gosc");
    if (nowe.some(n => !n)) { el.textContent = "Wpisz nazwę nowej drużyny."; el.hidden = false; return; }
    if (nowe.length && !confirm(`Dodać do ligi ${liga} ${nowe.length > 1 ? "nowe drużyny" : "nową drużynę"}: ${nowe.join(", ")}?`)) return;
    try { await api("/api/mecz-wlasny", { liga, data: fm.data.value, godzina: fm.godzina.value || null, gospodarz, gosc, nowe }); trasa(); }
    catch (err) { el.textContent = err.message; el.hidden = false; }
  };
  widok.querySelectorAll("[data-usun]").forEach(b => b.onclick = async () => {
    if (!confirm(`Usunąć mecz ${b.dataset.opis} z terminarza?`)) return;
    try { await api("/api/mecz-wlasny", { mecz_id: b.dataset.usun, usun: true }); trasa(); } catch (err) { blad(err); }
  });
  widok.querySelectorAll("[data-cofnij]").forEach(b => b.onclick = async () => {
    try { await api("/api/wynik", { mecz_id: b.dataset.cofnij, cofnij: true }); trasa(); } catch (err) { blad(err); }
  });
}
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
  const nazwa = sciezka === "/mecz" ? "mecze" : sciezka === "/wlasny" ? "wlasny" : sciezka === "/dane" ? "dane" : sciezka === "/dziennik" ? "dziennik" : sciezka === "/kupon" ? "kupon" : sciezka === "/tabele" ? "tabele" : "mecze";
  kuponLicznik();
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("tu", a.dataset.widok === nazwa));
  let p;
  if (sciezka === "/mecz") p = widokMecz(nr, parametry);
  else if (sciezka === "/wlasny") p = widokWlasny(nr);
  else if (sciezka === "/dane") p = widokDane(nr);
  else if (sciezka === "/dziennik") p = widokDziennik(nr);
  else if (sciezka === "/kupon") p = widokKupon(nr);
  else if (sciezka === "/tabele") p = widokTabele(nr, parametry);
  else p = widokMecze(nr);
  p.catch(e => { if (nr === licznikWidokow) pokazBlad(e); });
  if (sciezka !== "/dane") odswiezPasek();
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); trasa(); });
trasa();
