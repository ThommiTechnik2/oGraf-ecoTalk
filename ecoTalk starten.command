#!/bin/bash
# Doppelklick auf dem Mac: öffnet ein Terminal und startet dasselbe wie unter Linux.
# CasparCG gibt es auf dem Mac nicht – der Grafik-Server läuft trotzdem, zum Prüfen
# im Browser (Controller, Vorschau, Renderer-Seite).
cd "$(dirname "$0")" || exit 1
exec bash "./ecoTalk starten.sh" "$@"
