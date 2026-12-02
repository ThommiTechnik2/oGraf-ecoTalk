/**
 * Gemeinsames Modul aller ecoTalk-Grafiken.
 *
 * Wird von verteilen.py in jede Grafik als «gemeinsam.mjs» kopiert – jede oGraf-Grafik muss
 * laut EBU-Richtlinie ein vollständiges Paket sein, deshalb Kopien statt Verknüpfungen.
 * Gepflegt wird die Datei nur hier: Komponenten/_gemeinsam/js/gemeinsam.mjs
 *
 * Enthält, was in allen Grafiken gleich ist: Farben, Schriften, das zweizeilige
 * «eco talk»-Logo und den oGraf-Lebenszyklus (load/dispose/play/stop/update/custom).
 *
 * Alle Zahlen sind aus den Aufnahmen in referenz/ Bild für Bild gemessen, im Raster 1920x1080.
 */

export const W = 1920
export const H = 1080

// Versalhöhe der SRG SSR Type im Verhältnis zur Schriftgrösse (gemessen: 67.3 bei 100 px).
// Damit stehen Versalien in einer Box mittig, auch wenn ein langer Text kleiner gesetzt wird.
export const CAP = 0.673

// Gemessen aus der Sendung. Das ist, was auf Sendung war – nicht die Werte aus einem
// Markenhandbuch. Liegen die offiziellen Farbwerte vor, können sie hier ersetzt werden.
export const FARBE = {
  rot: '#70061a',        // Balken der Bauchbinde und des Abspanns (gemessen, sehr konstant)
  weiss: '#ffffff',      // Logo, Name, Abspanntext
  flaeche: '#fefefe',    // helle Fläche der Funktionszeile
  dunkel: '#323232',     // Text auf der hellen Fläche
  srf: '#ad001e'         // SRF- und SRG-SSR-Signet (gemessen #aa001c … #af0021)
}

export const FONT_FAMILY = 'ecoTalk Text'
export const FONT_FALLBACK = '"SRG SSR Type Text", "SRG SSR Type", "Helvetica Neue", Arial, sans-serif'

// Schriftschnitte, aus den Strichstärken im Verhältnis zur Versalhöhe bestimmt
export const GEWICHT = {
  licht: 300,     // Name in der Bauchbinde (Strich 5 px bei Versalhöhe 55) und «Ein Angebot der»
  normal: 400,    // Funktionszeile, Rollen und Datum im Abspann
  fett: 700,      // Namen und URL im Abspann, «SRG SSR»
  schwer: 900     // das Logo
}

// ---------------------------------------------------------------------------
//  Logo «eco talk»
//
//  Zweizeilig, sehr fett, weiss. «talk» sitzt eingerückt unter «eco» – gemessen in der
//  Bauchbinde: «eco» von x 68 bis 219, Grundlinie 918; «talk» beginnt bei x 123,
//  Grundlinie 984. Das Logo ragt oben und unten über den Balken hinaus.
//
//  Die Schriftgrösse wird nicht geraten, sondern beim Laden so gesetzt, dass «eco»
//  genau ECO_BREITE breit wird. Damit sitzt das Logo unabhängig von der Schriftdatei.
// ---------------------------------------------------------------------------
export const LOGO = {
  ecoBreite: 158,        // Vorbreite von «eco», so dass die Schrift selbst 152 px breit wird
                         // (Referenz: «eco» von x 68 bis 219). Gegen das Rendern geprüft.
  talkEinzug: 58,        // «talk» beginnt bei x 123, also 58 px rechts vom Textanfang
  zeilenabstand: 66,     // Grundlinie «talk» unter Grundlinie «eco»
  ueberOben: 54,         // «eco» reicht 54 px über seine Grundlinie (x-Höhe)
  unterUnten: 0
}

/** Markup des Logos. Die Grösse setzt logoEinpassen(), sobald die Schrift da ist. */
export function logoSvg () {
  return `<g class="logo">
      <text class="logo-eco"  x="0" y="0">eco</text>
      <text class="logo-talk" x="0" y="0">talk</text>
    </g>`
}

export function logoCss () {
  return `.logo text { fill: ${FARBE.weiss}; font-weight: ${GEWICHT.schwer};
            font-family: ${FONT_FAMILY}, ${FONT_FALLBACK}; white-space: pre; }`
}

/**
 * Logo auf die gemessene Breite bringen und setzen.
 * @param {SVGGElement} gruppe  die <g class="logo">
 * @param {number} x            linke Kante von «eco»
 * @param {number} grundlinie   Grundlinie von «eco»
 * @param {number} faktor       1 = Bauchbinde, kleiner für den Abspann
 */
export function logoEinpassen (gruppe, x, grundlinie, faktor = 1) {
  const eco = gruppe.querySelector('.logo-eco')
  const talk = gruppe.querySelector('.logo-talk')
  const ziel = LOGO.ecoBreite * faktor
  eco.style.fontSize = '100px'
  talk.style.fontSize = '100px'
  const breite = eco.getComputedTextLength() || 1
  const groesse = (100 * ziel) / breite
  eco.style.fontSize = `${groesse}px`
  talk.style.fontSize = `${groesse}px`
  talk.setAttribute('x', String(LOGO.talkEinzug * faktor))
  talk.setAttribute('y', String(LOGO.zeilenabstand * faktor))
  gruppe.setAttribute('transform', `translate(${x} ${grundlinie})`)
}

// ---------------------------------------------------------------------------
//  Zeiten – aus den Referenzen gemessen
// ---------------------------------------------------------------------------
export const T = {
  ein: 700,          // Bauchbinde: Balken wächst, Inhalt schiebt sich herein
  aus: 690,          // spiegelbildlich
  versatz: 110,      // der Name startet 110 ms nach dem Logo
  freigeben: 120,    // am Schluss gibt der Beschnitt das überstehende Logo frei
  weg: 175,          // so weit unterhalb startet der Inhalt der Bauchbinde
  abspannEin: 410,   // der Abspannbalken ist flacher und damit schneller
  abspannKarte: 280, // Rolle von Karte 1 auf Karte 2
  abspannStand: 2600 // wie lange Karte 1 steht, bevor Karte 2 kommt
}

export const KURVE_EIN = 'cubic-bezier(0, 0, 0.2, 1)'     // gebremst, passt auf alle Messreihen
export const KURVE_AUS = 'cubic-bezier(0.8, 0, 1, 1)'     // das Spiegelbild davon

/** Schriften aus fonts/fonts.json. Fehlende Dateien werden übersprungen (Rückfall: Systemschrift). */
export async function schriftenLaden (modulUrl) {
  try {
    const basis = new URL('./fonts/', modulUrl)
    const r = await fetch(new URL('fonts.json', basis))
    if (!r.ok) return
    const liste = await r.json()
    await Promise.all((liste.schriften || []).map(async f => {
      try {
        const face = new FontFace(FONT_FAMILY, `url("${new URL(f.datei, basis)}")`,
          { weight: String(f.gewicht || 400), style: f.stil || 'normal' })
        await Promise.race([face.load(), new Promise((_, rej) => setTimeout(() => rej(new Error('Zeit')), 3000))])
        document.fonts.add(face)
      } catch (e) { /* Datei fehlt oder ungültig: Rückfallschrift */ }
    }))
  } catch (e) { /* keine fonts.json */ }
}

/**
 * Basis aller Grafiken: oGraf-Lebenszyklus, Warteschlange und Animationshilfen.
 *
 * Eine Unterklasse liefert:
 *   SCHRITTE        Anzahl Schritte (muss zu stepCount im Manifest passen)
 *   _css()          Stylesheet
 *   _svg()          Inhalt des <svg>
 *   _bezug(q)       Elemente merken (wird nach dem Aufbau aufgerufen)
 *   _normalisieren(daten)
 *   _hatInhalt()    false = die Grafik bleibt aus (z. B. leerer Name)
 *   _textSetzen()
 *   _ein(skip, schritt)
 *   _aus(skip)
 *   _zuSchritt(ziel, skip)   nur bei SCHRITTE > 1
 *   _wechseln(skip)          Text tauschen, während die Grafik auf Sendung ist
 *
 * Geometrie wird durchgehend über style gesetzt, nicht über Attribute: die Animationen
 * schreiben mit commitStyles() Inline-Styles, die Attribute sonst überstimmen würden.
 */
export class EcoTalkGrafik extends HTMLElement {
  SCHRITTE = 1

  constructor () {
    super()
    this._data = {}
    this._step = undefined
    this._sichtbar = false
    this._laufend = new Set()
    this._warteschlange = Promise.resolve()
  }

  // ---------------- oGraf: Pflichtmethoden ----------------

  async load (params) {
    this._data = this._normalisieren({ ...this.DEFAULTS, ...(params?.data || {}) })
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' })
    this.shadowRoot.innerHTML = `<style>${this._css()}</style>
      <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">
        ${this._svg()}
      </svg>`
    const q = s => this.shadowRoot.querySelector(s)
    this._gruppe = q('.gruppe')
    this._bezug(q)
    await schriftenLaden(this.MODUL_URL)
    this._textSetzen()
    return { statusCode: 200, statusMessage: 'Geladen' }
  }

  async dispose () {
    this._alleAnimationenBeenden()
    if (this.shadowRoot) this.shadowRoot.innerHTML = ''
    return { statusCode: 200, statusMessage: 'Entladen' }
  }

  playAction (params = {}) {
    return this._einreihen(async () => {
      const skip = !!params.skipAnimation
      const ziel = (Number.isInteger(params.goto) && params.goto >= 0)
        ? params.goto
        : (this._step ?? -1) + (Number.isInteger(params.delta) ? params.delta : 1)
      if (ziel >= this.SCHRITTE || !this._hatInhalt()) {
        await this._aus(skip)
        return { statusCode: 200, statusMessage: 'Ausgeblendet', currentStep: undefined }
      }
      if (!this._sichtbar) await this._ein(skip, ziel)
      else if (ziel !== this._step) await this._zuSchritt(ziel, skip)
      this._step = ziel
      return { statusCode: 200, statusMessage: 'OK', currentStep: ziel }
    })
  }

  stopAction (params = {}) {
    return this._einreihen(async () => {
      await this._aus(!!params.skipAnimation)
      return { statusCode: 200, statusMessage: 'Ausgeblendet' }
    })
  }

  updateAction (params = {}) {
    return this._einreihen(async () => {
      const neu = this._normalisieren({ ...this._data, ...(params.data || {}) })
      const gleich = Object.keys(neu).every(k => neu[k] === this._data[k])
      this._data = neu
      if (!this._sichtbar) { this._textSetzen(); return { statusCode: 200, statusMessage: 'Aktualisiert' } }
      if (gleich) return { statusCode: 200, statusMessage: 'Unverändert' }
      if (!this._hatInhalt()) { await this._aus(!!params.skipAnimation); return { statusCode: 200, statusMessage: 'Leer, ausgeblendet' } }
      await this._wechseln(!!params.skipAnimation)
      return { statusCode: 200, statusMessage: 'Aktualisiert' }
    })
  }

  customAction (params = {}) {
    return Promise.resolve({ statusCode: 400, statusMessage: `Unbekannte customAction: ${params.id}` })
  }

  // ---------------- Hilfen ----------------

  _zuSchritt (ziel, skip) { return Promise.resolve() }

  _anim (el, keyframes, optionen, skip) {
    const a = el.animate(keyframes, { fill: 'forwards', ...optionen, ...(skip ? { duration: 0, delay: 0 } : {}) })
    this._laufend.add(a)
    return a.finished.then(() => {
      try { a.commitStyles() } catch (e) { /* Element nicht mehr im DOM */ }
      a.cancel()
    }).catch(() => {}).finally(() => this._laufend.delete(a))
  }

  _alleAnimationenBeenden () {
    for (const a of [...this._laufend]) { try { a.finish() } catch (e) { /* bereits beendet */ } }
  }

  _einreihen (fn) {
    const p = this._warteschlange.then(fn, fn)
    this._warteschlange = p.catch(() => {})
    return p.catch(e => ({ statusCode: 500, statusMessage: String(e && e.message ? e.message : e) }))
  }

  /**
   * Text setzen und zu lange Texte schmaler ziehen.
   * Gibt die Breite des Textes zurück (ohne Polster).
   */
  _textBreite (el, text, groesse, maxBreite) {
    el.textContent = text
    let s = groesse
    el.style.fontSize = `${s}px`
    let breite = el.getComputedTextLength()
    while (maxBreite && breite > maxBreite && s > groesse * 0.6) {
      s -= 1
      el.style.fontSize = `${s}px`
      breite = el.getComputedTextLength()
    }
    return breite
  }
}
