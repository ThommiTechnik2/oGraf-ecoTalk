/**
 * ecoTalk – Bauchbinde
 *
 * Ein roter Balken unten links, bündig mit dem linken Bildrand. Links das zweizeilige
 * «eco talk»-Logo (das oben und unten über den Balken hinausragt), rechts daneben der Name.
 * Ist eine Funktion angegeben, steht sie darunter als dunkler Text auf einer hellen Fläche.
 *
 * Damit deckt diese eine Grafik beide Varianten ab: nur Name (zeile2 leer) und
 * Name mit Funktion. Im Controller sind es trotzdem zwei Knöpfe.
 *
 * Bewegung (aus referenz/ gemessen):
 *   Balken und helle Fläche wachsen aus derselben Naht bei y 975 auseinander –
 *   der Balken nach oben, die Fläche nach unten, beide in 700 ms gebremst.
 *   Logo und Name schieben sich dabei von unten herein und werden vom Balken beschnitten;
 *   der Name startet 110 ms nach dem Logo. Erst ganz am Schluss gibt der Beschnitt das
 *   überstehende Logo frei. Ausgeblendet wird spiegelbildlich in 690 ms.
 */
import {
  W, H, CAP, FARBE, FONT_FAMILY, FONT_FALLBACK, GEWICHT, T, KURVE_EIN, KURVE_AUS,
  EcoTalkGrafik, logoSvg, logoCss, logoEinpassen
} from './gemeinsam.mjs'

// ---- Geometrie, alles gemessen im Raster 1920x1080 -------------------------
const NAHT = 975          // Balken und Fläche wachsen von hier auseinander

const BALKEN = {
  unten: 974.5,           // Unterkante, in beiden Referenzen gleich
  hoehe: 104,             // exakt 104.0 in beiden Referenzen
  links: 0,               // bündig mit dem Bildrand
  polster: 19,            // rechts hinter dem Namen
  minRechts: 847          // kürzere Namen machen den Balken nicht schmaler
}
// Zur Mindestbreite: in der einen Referenz endet der Balken bei 852 (langer Name, Polster 20),
// in der anderen bei 847 (kürzerer Name, Polster 41). Beide Werte kommen heraus, wenn der
// Balken dem Text folgt, aber nie schmaler als 847 wird. Zwei Messpunkte sind wenig –
// taucht ein noch kürzerer Name auf, ist das der Wert zum Nachprüfen.
const BALKEN_OBEN = BALKEN.unten - BALKEN.hoehe        // 870.5

const LOGO_X = 65         // Textanfang des Logos; «eco» setzt damit bei x 68 an
const LOGO_GRUNDLINIE = 918

const NAME = {
  x: 362,                 // Textanfang (Ink: «T» bei 363, «E» bei 368)
  grundlinie: 951,
  versalhoehe: 53.5,      // gegen das Rendern geprüft: ergibt dieselbe Textbreite wie die Referenz
  maxBreite: 1300
}

const FLAECHE = {
  oben: 976,
  hoehe: 60,              // bis y 1036
  links: 0,
  polster: 25
}
const FUNKTION = {
  x: 364,
  grundlinie: 1020,
  versalhoehe: 29.5,      // gegen das Rendern geprüft (ergibt die Textbreite der Referenz)
  maxBreite: 1300
}

// Beschnitt: während der Bewegung der Balken selbst, am Schluss grosszügig,
// damit «eco» oben und «talk» unten überstehen dürfen.
const CLIP_FREI = { oben: 856, unten: 992 }

const WEG_OBEN = T.weg    // 175 px, aus der Bewegung des Logos zurückgerechnet
const WEG_UNTEN = 100     // Funktionstext kommt von oben; nicht so sicher gemessen wie oben

export default class Bauchbinde extends EcoTalkGrafik {
  MODUL_URL = import.meta.url
  SCHRITTE = 1
  DEFAULTS = { zeile1: '', zeile2: '' }

  _normalisieren (d) {
    return { zeile1: String(d.zeile1 ?? '').trim(), zeile2: String(d.zeile2 ?? '').trim() }
  }

  _hatInhalt () { return this._data.zeile1.length > 0 }

  _css () {
    return `:host { display: block; width: 100%; height: 100%; }
      svg { width: 100%; height: 100%; display: block; overflow: visible; }
      .gruppe { opacity: 0; }
      text { font-family: ${FONT_FAMILY}, ${FONT_FALLBACK}; white-space: pre; }
      .name { fill: ${FARBE.weiss}; font-weight: ${GEWICHT.licht};
              font-size: ${NAME.versalhoehe / CAP}px; }
      .funktion { fill: ${FARBE.dunkel}; font-weight: ${GEWICHT.normal};
              font-size: ${FUNKTION.versalhoehe / CAP}px; }
      ${logoCss()}`
  }

  _svg () {
    return `
      <defs>
        <clipPath id="clipOben"><rect class="clipOben" x="0" y="${BALKEN.unten}" width="${W}" height="0"/></clipPath>
        <clipPath id="clipUnten"><rect class="clipUnten" x="0" y="${FLAECHE.oben}" width="${W}" height="0"/></clipPath>
      </defs>
      <g class="gruppe">
        <rect class="balken" x="${BALKEN.links}" y="${BALKEN.unten}" width="0" height="0" fill="${FARBE.rot}"/>
        <rect class="flaeche" x="${FLAECHE.links}" y="${FLAECHE.oben}" width="0" height="0" fill="${FARBE.flaeche}"/>
        <g clip-path="url(#clipOben)">
          <g class="schubLogo">${logoSvg()}</g>
          <g class="schubName">
            <text class="name" x="${NAME.x}" y="${NAME.grundlinie}"></text>
          </g>
        </g>
        <g clip-path="url(#clipUnten)">
          <g class="schubFunktion">
            <text class="funktion" x="${FUNKTION.x}" y="${FUNKTION.grundlinie}"></text>
          </g>
        </g>
      </g>`
  }

  _bezug (q) {
    this._balken = q('.balken')
    this._flaeche = q('.flaeche')
    this._clipOben = q('.clipOben')
    this._clipUnten = q('.clipUnten')
    this._schubLogo = q('.schubLogo')
    this._schubName = q('.schubName')
    this._schubFunktion = q('.schubFunktion')
    this._logo = q('.logo')
    this._name = q('.name')
    this._funktion = q('.funktion')
  }

  /** Texte setzen und daraus die beiden Breiten bestimmen. */
  _textSetzen () {
    logoEinpassen(this._logo, LOGO_X, LOGO_GRUNDLINIE, 1)
    const bName = this._textBreite(this._name, this._data.zeile1, NAME.versalhoehe / CAP, NAME.maxBreite)
    this._balkenBreite = Math.round(Math.max(BALKEN.minRechts, NAME.x + bName + BALKEN.polster))
    if (this._data.zeile2) {
      const bFunk = this._textBreite(this._funktion, this._data.zeile2, FUNKTION.versalhoehe / CAP, FUNKTION.maxBreite)
      this._flaecheBreite = Math.round(FUNKTION.x + bFunk + FLAECHE.polster)
    } else {
      this._funktion.textContent = ''
      this._flaecheBreite = 0
    }
    this._balken.style.width = `${this._balkenBreite}px`
    this._flaeche.style.width = `${this._flaecheBreite}px`
  }

  _hatFunktion () { return this._data.zeile2.length > 0 }

  // ---------------- Bewegung ----------------

  _ein (skip) {
    this._gruppe.style.opacity = '1'
    this._sichtbar = true
    const dauer = T.ein
    const gesamt = dauer + T.freigeben
    const anteil = dauer / gesamt

    const laeufe = [
      // Balken wächst von der Naht nach oben
      this._anim(this._balken,
        [{ y: `${BALKEN.unten}px`, height: '0px' }, { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px` }],
        { duration: dauer, easing: KURVE_EIN }, skip),
      // Beschnitt folgt dem Balken und gibt am Schluss das überstehende Logo frei
      this._anim(this._clipOben, [
        { y: `${BALKEN.unten}px`, height: '0px', easing: KURVE_EIN },
        { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px`, offset: anteil, easing: 'linear' },
        { y: `${CLIP_FREI.oben}px`, height: `${CLIP_FREI.unten - CLIP_FREI.oben}px` }
      ], { duration: gesamt }, skip),
      // Logo und Name schieben sich von unten herein
      this._anim(this._schubLogo, [{ transform: `translateY(${WEG_OBEN}px)` }, { transform: 'translateY(0px)' }],
        { duration: dauer, easing: KURVE_EIN }, skip),
      this._anim(this._schubName, [{ transform: `translateY(${WEG_OBEN}px)` }, { transform: 'translateY(0px)' }],
        { duration: dauer, delay: T.versatz, easing: KURVE_EIN }, skip)
    ]

    if (this._hatFunktion()) {
      laeufe.push(
        this._anim(this._flaeche,
          [{ y: `${FLAECHE.oben}px`, height: '0px' }, { y: `${FLAECHE.oben}px`, height: `${FLAECHE.hoehe}px` }],
          { duration: dauer, easing: KURVE_EIN }, skip),
        this._anim(this._clipUnten,
          [{ y: `${FLAECHE.oben}px`, height: '0px' }, { y: `${FLAECHE.oben}px`, height: `${FLAECHE.hoehe}px` }],
          { duration: dauer, easing: KURVE_EIN }, skip),
        this._anim(this._schubFunktion,
          [{ transform: `translateY(${-WEG_UNTEN}px)` }, { transform: 'translateY(0px)' }],
          { duration: dauer, delay: T.versatz, easing: KURVE_EIN }, skip)
      )
    }
    return Promise.all(laeufe)
  }

  async _aus (skip) {
    if (!this._sichtbar) { this._step = undefined; return }
    const dauer = T.aus
    const gesamt = dauer + T.freigeben
    const anteil = T.freigeben / gesamt

    await Promise.all([
      this._anim(this._balken,
        [{ y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px` }, { y: `${BALKEN.unten}px`, height: '0px' }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._clipOben, [
        { y: `${CLIP_FREI.oben}px`, height: `${CLIP_FREI.unten - CLIP_FREI.oben}px`, easing: 'linear' },
        { y: `${BALKEN_OBEN}px`, height: `${BALKEN.hoehe}px`, offset: anteil, easing: KURVE_AUS },
        { y: `${BALKEN.unten}px`, height: '0px' }
      ], { duration: gesamt }, skip),
      this._anim(this._schubLogo, [{ transform: 'translateY(0px)' }, { transform: `translateY(${WEG_OBEN}px)` }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._schubName, [{ transform: 'translateY(0px)' }, { transform: `translateY(${WEG_OBEN}px)` }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._flaeche,
        [{ y: `${FLAECHE.oben}px`, height: `${FLAECHE.hoehe}px` }, { y: `${FLAECHE.oben}px`, height: '0px' }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._clipUnten,
        [{ y: `${FLAECHE.oben}px`, height: `${FLAECHE.hoehe}px` }, { y: `${FLAECHE.oben}px`, height: '0px' }],
        { duration: dauer, easing: KURVE_AUS }, skip),
      this._anim(this._schubFunktion,
        [{ transform: 'translateY(0px)' }, { transform: `translateY(${-WEG_UNTEN}px)` }],
        { duration: dauer, easing: KURVE_AUS }, skip)
    ])
    this._gruppe.style.opacity = '0'
    this._sichtbar = false
    this._step = undefined
  }

  /**
   * Text tauschen, während die Bauchbinde auf Sendung ist: kurz raus, neu setzen, wieder rein.
   * Es bleibt bei der halben Zeit – ein Wechsel soll nicht so lange dauern wie ein Neuaufbau.
   */
  async _wechseln (skip) {
    const halb = Math.round(T.aus * 0.45)
    await Promise.all([
      this._anim(this._schubLogo, [{ opacity: 1 }, { opacity: 0 }], { duration: halb, easing: 'ease-in' }, skip),
      this._anim(this._schubName, [{ opacity: 1 }, { opacity: 0 }], { duration: halb, easing: 'ease-in' }, skip),
      this._anim(this._schubFunktion, [{ opacity: 1 }, { opacity: 0 }], { duration: halb, easing: 'ease-in' }, skip)
    ])
    const alteBreite = this._balkenBreite
    const alteFlaeche = this._flaecheBreite
    this._textSetzen()
    // Breiten laufen weich auf das neue Mass
    this._balken.style.width = `${alteBreite}px`
    this._flaeche.style.width = `${alteFlaeche}px`
    await Promise.all([
      this._anim(this._balken, [{ width: `${alteBreite}px` }, { width: `${this._balkenBreite}px` }],
        { duration: halb, easing: 'ease-in-out' }, skip),
      this._anim(this._flaeche, [{ width: `${alteFlaeche}px` }, { width: `${this._flaecheBreite}px` }],
        { duration: halb, easing: 'ease-in-out' }, skip),
      this._anim(this._schubLogo, [{ opacity: 0 }, { opacity: 1 }], { duration: halb, easing: 'ease-out' }, skip),
      this._anim(this._schubName, [{ opacity: 0 }, { opacity: 1 }], { duration: halb, easing: 'ease-out' }, skip),
      this._anim(this._schubFunktion, [{ opacity: 0 }, { opacity: 1 }], { duration: halb, easing: 'ease-out' }, skip)
    ])
  }
}
