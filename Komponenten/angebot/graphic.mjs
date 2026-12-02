/**
 * ecoTalk – «Ein Angebot der SRG SSR»
 *
 * Unten rechts: heller Text direkt im Bild, dahinter das rote SRG-SSR-Signet.
 * Kein Balken, keine Fläche – nur Text und Signet.
 *
 * Bewegung (aus referenz/ gemessen):
 *   Beides öffnet sich aus derselben senkrechten Naht an der linken Kante des Signets
 *   (x 1614): das Signet wächst nach rechts, der Text wird nach links aufgedeckt.
 *   Der Text setzt 150 ms nach dem Signet ein. Zusammen rund 710 ms, gebremst.
 *   Ausgeblendet wird nicht zurück, sondern weiter: das Signet wandert mit seiner
 *   linken Kante nach rechts aus dem Bild seiner selbst, in 600 ms.
 *
 * Feste Texte – es gibt nichts einzugeben.
 */
import {
  W, H, CAP, FARBE, FONT_FAMILY, FONT_FALLBACK, GEWICHT, KURVE_EIN, KURVE_AUS,
  EcoTalkGrafik
} from './gemeinsam.mjs'

// ---- Geometrie, gemessen --------------------------------------------------
const NAHT = 1614          // linke Kante des Signets, von hier wächst alles auseinander

const SIGNET = {
  links: NAHT,
  breite: 199,             // bis x 1812
  oben: 912,
  hoehe: 67                // bis y 978
}
const SIGNET_TEXT = {
  versalhoehe: 32,
  grundlinie: 961
}
const VORTEXT = {
  rechts: 1601,            // der Text endet hier, 13 px vor dem Signet
  versalhoehe: 21.6,       // gegen das Rendern geprüft (ergibt die Textbreite der Referenz)
  grundlinie: 955
}

const T_EIN = 710
const T_AUS = 600
const VERSATZ = 150        // der Text startet nach dem Signet

export default class Angebot extends EcoTalkGrafik {
  MODUL_URL = import.meta.url
  SCHRITTE = 1
  DEFAULTS = {}

  _normalisieren () { return {} }
  _hatInhalt () { return true }

  _css () {
    return `:host { display: block; width: 100%; height: 100%; }
      svg { width: 100%; height: 100%; display: block; overflow: visible; }
      .gruppe { opacity: 0; }
      text { font-family: ${FONT_FAMILY}, ${FONT_FALLBACK}; white-space: pre; }
      .vortext { fill: ${FARBE.weiss}; font-weight: ${GEWICHT.licht};
                 font-size: ${VORTEXT.versalhoehe / CAP}px; text-anchor: end; }
      .signettext { fill: ${FARBE.weiss}; font-weight: ${GEWICHT.fett};
                 font-size: ${SIGNET_TEXT.versalhoehe / CAP}px; text-anchor: middle; }`
  }

  _svg () {
    return `
      <defs>
        <clipPath id="clipSignet"><rect class="clipSignet" x="${NAHT}" y="${SIGNET.oben - 10}" width="0" height="${SIGNET.hoehe + 20}"/></clipPath>
        <clipPath id="clipVortext"><rect class="clipVortext" x="${NAHT}" y="${VORTEXT.grundlinie - 60}" width="0" height="90"/></clipPath>
      </defs>
      <g class="gruppe">
        <g clip-path="url(#clipVortext)">
          <text class="vortext" x="${VORTEXT.rechts}" y="${VORTEXT.grundlinie}">Ein Angebot der</text>
        </g>
        <g clip-path="url(#clipSignet)">
          <rect class="signet" x="${SIGNET.links}" y="${SIGNET.oben}" width="${SIGNET.breite}" height="${SIGNET.hoehe}" fill="${FARBE.srf}"/>
          <text class="signettext" x="${SIGNET.links + SIGNET.breite / 2}" y="${SIGNET_TEXT.grundlinie}">SRG SSR</text>
        </g>
      </g>`
  }

  _bezug (q) {
    this._clipSignet = q('.clipSignet')
    this._clipVortext = q('.clipVortext')
  }

  _textSetzen () { /* feste Texte */ }

  _ein (skip) {
    this._gruppe.style.opacity = '1'
    this._sichtbar = true
    return Promise.all([
      // Signet: Beschnitt öffnet von der Naht nach rechts
      this._anim(this._clipSignet,
        [{ x: `${NAHT}px`, width: '0px' }, { x: `${NAHT}px`, width: `${SIGNET.breite}px` }],
        { duration: T_EIN, easing: KURVE_EIN }, skip),
      // Text: Beschnitt öffnet von der Naht nach links
      this._anim(this._clipVortext,
        [{ x: `${NAHT}px`, width: '0px' }, { x: `${NAHT - 400}px`, width: '400px' }],
        { duration: T_EIN, delay: VERSATZ, easing: KURVE_EIN }, skip)
    ])
  }

  async _aus (skip) {
    if (!this._sichtbar) { this._step = undefined; return }
    const rechts = SIGNET.links + SIGNET.breite
    await Promise.all([
      // das Signet wird von links her zugeschoben, bis nichts mehr da ist
      this._anim(this._clipSignet,
        [{ x: `${NAHT}px`, width: `${SIGNET.breite}px` }, { x: `${rechts}px`, width: '0px' }],
        { duration: T_AUS, easing: KURVE_AUS }, skip),
      this._anim(this._clipVortext,
        [{ x: `${NAHT - 400}px`, width: '400px' }, { x: `${NAHT}px`, width: '0px' }],
        { duration: T_AUS, easing: KURVE_AUS }, skip)
    ])
    this._gruppe.style.opacity = '0'
    this._sichtbar = false
    this._step = undefined
  }

  _wechseln () { return Promise.resolve() }
}
