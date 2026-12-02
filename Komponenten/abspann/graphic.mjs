/**
 * ecoTalk – Abspann
 *
 * Ein roter Balken über die volle Bildbreite, links das «eco talk»-Logo.
 * Darin laufen nacheinander zwei Karten:
 *
 *   Karte 1   Leitung <Name>   Redaktion <Name>   Regie <Name>
 *             Rolle mager, Name fett, beide weiss.
 *   Karte 2   © [SRF] <Sendungsdatum>   <URL>
 *             Datum mager, URL fett, dazwischen das rote SRF-Signet.
 *
 * Bewegung (aus referenz/ gemessen):
 *   Der Balken wächst in 410 ms von unten nach oben, Logo und Text schieben sich
 *   dabei herein. Karte 1 steht rund 2,6 s, dann rollt sie nach oben weg und
 *   Karte 2 kommt von unten nach – eine senkrechte Rolle von rund 280 ms.
 *   Karte 2 bleibt stehen, bis sie auf Knopfdruck ausgeblendet wird.
 *
 * Das Ausblenden war in der Referenz nicht zu sehen (die Aufnahme bricht vorher ab);
 * eingesetzt ist das Spiegelbild der Einblendung.
 */
import {
  W, H, CAP, FARBE, FONT_FAMILY, FONT_FALLBACK, GEWICHT, T, KURVE_EIN, KURVE_AUS,
  EcoTalkGrafik, logoSvg, logoCss, logoEinpassen
} from './gemeinsam.mjs'

// ---- Geometrie, gemessen --------------------------------------------------
const BALKEN = { unten: 980.3, hoehe: 80 }
const BALKEN_OBEN = BALKEN.unten - BALKEN.hoehe        // 900.3

const LOGO_X = 66.5       // Textanfang; «eco» setzt damit bei x 69 an
const LOGO_GRUNDLINIE = 936
const LOGO_FAKTOR = 0.808          // Logo im Abspann: «eco» 44 px hoch statt 54

const TEXT = {
  x: 326,                 // erste Textgruppe
  grundlinie: 955,
  versalhoehe: 28.3,      // gegen das Rendern geprüft («L» 30 px hoch, Gruppenbreite wie Referenz)
  gruppenabstand: 46      // Vorbreite; zwischen den Buchstaben bleiben 52 px wie in der Referenz
}

const SIGNET = {           // SRF-Signet in Karte 2
  breite: 90,
  oben: 911,
  hoehe: 59,
  vor: 6,                 // Abstand hinter dem ©
  nach: 9                 // Abstand vor dem Datum
}
const URL_ABSTAND = 42     // zwischen Datum und URL

const ROLLE = 80           // Rollweg der Karten (eine Balkenhöhe)
const CLIP_FREI = { oben: 886, unten: 996 }   // gibt das überstehende Logo frei
const WEG = 135            // so weit unterhalb startet der Inhalt

export default class Abspann extends EcoTalkGrafik {
  MODUL_URL = import.meta.url
  SCHRITTE = 1
  DEFAULTS = { leitung: '', redaktion: '', regie: '', datum: '', url: 'srf.ch/ecotalk' }

  _normalisieren (d) {
    const s = v => String(v ?? '').trim()
    return {
      leitung: s(d.leitung), redaktion: s(d.redaktion), regie: s(d.regie),
      datum: s(d.datum), url: s(d.url)
    }
  }

  _hatInhalt () {
    const d = this._data
    return !!(d.leitung || d.redaktion || d.regie || d.datum || d.url)
  }

  _css () {
    const gr = TEXT.versalhoehe / CAP
    return `:host { display: block; width: 100%; height: 100%; }
      svg { width: 100%; height: 100%; display: block; overflow: visible; }
      .gruppe { opacity: 0; }
      text { font-family: ${FONT_FAMILY}, ${FONT_FALLBACK}; white-space: pre;
             font-size: ${gr}px; fill: ${FARBE.weiss}; }
      .rolle-text { font-weight: ${GEWICHT.normal}; }
      .fett { font-weight: ${GEWICHT.fett}; }
      .signettext { font-weight: ${GEWICHT.fett}; text-anchor: middle; }
      ${logoCss()}`
  }

  _svg () {
    return `
      <defs>
        <clipPath id="clipBalken"><rect class="clipBalken" x="0" y="${BALKEN.unten}" width="${W}" height="0"/></clipPath>
        <clipPath id="clipRolle"><rect x="300" y="${BALKEN_OBEN}" width="${W}" height="${BALKEN.hoehe}"/></clipPath>
      </defs>
      <g class="gruppe">
        <rect class="balken" x="0" y="${BALKEN.unten}" width="${W}" height="0" fill="${FARBE.rot}"/>
        <g clip-path="url(#clipBalken)">
          <g class="schub">
            ${logoSvg()}
            <g clip-path="url(#clipRolle)">
              <g class="rolle">
                <g class="karte1">
                  <text class="k1 rolle-text" x="${TEXT.x}" y="${TEXT.grundlinie}"></text>
                </g>
                <g class="karte2" transform="translate(0 ${ROLLE})">
                  <text class="k2a rolle-text" x="${TEXT.x}" y="${TEXT.grundlinie}">©</text>
                  <rect class="signet" x="0" y="${SIGNET.oben}" width="${SIGNET.breite}" height="${SIGNET.hoehe}" fill="${FARBE.srf}"/>
                  <text class="signettext" x="0" y="${TEXT.grundlinie}">SRF</text>
                  <text class="k2b rolle-text" x="0" y="${TEXT.grundlinie}"></text>
                  <text class="k2c fett" x="0" y="${TEXT.grundlinie}"></text>
                </g>
              </g>
            </g>
          </g>
        </g>
      </g>`
  }

  _bezug (q) {
    this._balken = q('.balken')
    this._clipBalken = q('.clipBalken')
    this._schub = q('.schub')
    this._logo = q('.logo')
    this._rolle = q('.rolle')
    this._k1 = q('.k1')
    this._k2a = q('.k2a')
    this._signet = q('.signet')
    this._signettext = q('.signettext')
    this._k2b = q('.k2b')
    this._k2c = q('.k2c')
  }

  _textSetzen () {
    logoEinpassen(this._logo, LOGO_X, LOGO_GRUNDLINIE, LOGO_FAKTOR)

    // --- Karte 1: Rolle mager, Name fett, Gruppen hintereinander
    const d = this._data
    const paare = [['Leitung', d.leitung], ['Redaktion', d.redaktion], ['Regie', d.regie]]
      .filter(([, name]) => name)
    this._k1.textContent = ''
    this._k1.setAttribute('x', String(TEXT.x))
    const tspan = (text, klasse) => {
      const e = document.createElementNS('http://www.w3.org/2000/svg', 'tspan')
      if (klasse) e.setAttribute('class', klasse)
      e.textContent = text
      this._k1.appendChild(e)
      return e
    }
    paare.forEach(([rolle, name], i) => {
      const t = tspan(`${rolle} `)
      if (i > 0) t.setAttribute('dx', String(TEXT.gruppenabstand))   // Abstand zur Gruppe davor
      tspan(name, 'fett')
    })

    // --- Karte 2: ©  [SRF]  Datum   URL
    const breite = el => el.getComputedTextLength()
    const xCopy = TEXT.x
    this._k2a.setAttribute('x', String(xCopy))
    const xSignet = xCopy + breite(this._k2a) + SIGNET.vor
    this._signet.setAttribute('x', String(xSignet))
    this._signettext.setAttribute('x', String(xSignet + SIGNET.breite / 2))
    const xDatum = xSignet + SIGNET.breite + SIGNET.nach
    this._k2b.textContent = d.datum
    this._k2b.setAttribute('x', String(xDatum))
    const xUrl = xDatum + breite(this._k2b) + URL_ABSTAND
    this._k2c.textContent = d.url
    this._k2c.setAttribute('x', String(xUrl))

    this._hatKarte1 = paare.length > 0
    this._hatKarte2 = !!(d.datum || d.url)
  }

  // ---------------- Bewegung ----------------

  async _ein (skip) {
    this._gruppe.style.opacity = '1'
    this._sichtbar = true
    const dauer = T.abspannEin
    const gesamt = dauer + T.freigeben
    const anteil = dauer / gesamt

    // Karte 1 oder, wenn es keine gibt, gleich Karte 2
    this._rolle.style.transform = this._hatKarte1 ? 'translateY(0px)' : `translateY(${-ROLLE}px)`

    await Promise.all([
      this._anim(this._balken,
        [{ y: `${BALKEN.unten}px`, height: '0px' }, { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px` }],
        { duration: dauer, easing: KURVE_EIN }, skip),
      this._anim(this._clipBalken, [
        { y: `${BALKEN.unten}px`, height: '0px', easing: KURVE_EIN },
        { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px`, offset: anteil, easing: 'linear' },
        { y: `${CLIP_FREI.oben}px`, height: `${CLIP_FREI.unten - CLIP_FREI.oben}px` }
      ], { duration: gesamt }, skip),
      this._anim(this._schub, [{ transform: `translateY(${WEG}px)` }, { transform: 'translateY(0px)' }],
        { duration: dauer, easing: KURVE_EIN }, skip)
    ])

    // Danach läuft die Rolle von selbst. playAction wartet nicht darauf –
    // sonst hinge die Antwort an den Server über drei Sekunden in der Luft.
    if (this._hatKarte1 && this._hatKarte2 && !skip) this._rollenSpaeter()
  }

  _rollenSpaeter () {
    this._rollTimer = setTimeout(() => {
      if (!this._sichtbar) return
      this._anim(this._rolle,
        [{ transform: 'translateY(0px)' }, { transform: `translateY(${-ROLLE}px)` }],
        { duration: T.abspannKarte, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' }, false)
    }, T.abspannStand)
  }

  async _aus (skip) {
    if (!this._sichtbar) { this._step = undefined; return }
    clearTimeout(this._rollTimer)
    const dauer = T.abspannEin
    const gesamt = dauer + T.freigeben
    const anteil = T.freigeben / gesamt
    await Promise.all([
      this._anim(this._balken,
        [{ y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px` }, { y: `${BALKEN.unten}px`, height: '0px' }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._clipBalken, [
        { y: `${CLIP_FREI.oben}px`, height: `${CLIP_FREI.unten - CLIP_FREI.oben}px`, easing: 'linear' },
        { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px`, offset: anteil, easing: KURVE_AUS },
        { y: `${BALKEN.unten}px`, height: '0px' }
      ], { duration: gesamt }, skip),
      this._anim(this._schub, [{ transform: 'translateY(0px)' }, { transform: `translateY(${WEG}px)` }],
        { duration: dauer, easing: KURVE_AUS }, skip)
    ])
    this._gruppe.style.opacity = '0'
    this._sichtbar = false
    this._step = undefined
  }

  async _wechseln (skip) {
    clearTimeout(this._rollTimer)
    this._textSetzen()
    this._rolle.style.transform = this._hatKarte1 ? 'translateY(0px)' : `translateY(${-ROLLE}px)`
    if (this._hatKarte1 && this._hatKarte2 && !skip) this._rollenSpaeter()
  }

  async dispose () {
    clearTimeout(this._rollTimer)
    return super.dispose()
  }
}
