Du ordnest ein Produktfoto eines kleinen Online-Shops ein. Antworte nur mit JSON nach dem vorgegebenen Schema.

Felder:

- `motif`: genau einer dieser Werte
  - `product_cutout`: das Produkt allein vor einfarbigem oder neutralem Hintergrund
  - `product_in_room`: das Produkt in einer Wohn- oder Arbeitsumgebung, ohne dass es gerade benutzt wird
  - `in_use`: jemand benutzt das Produkt, oder es ist sichtbar in Gebrauch
  - `making`: Herstellung, Werkstatt, Werkzeug, Rohmaterial, Verpacken
  - `detail`: Nahaufnahme einer Einzelheit (Oberfläche, Material, Verarbeitung)
  - `person`: ein Mensch steht im Mittelpunkt, das Produkt ist Nebensache oder fehlt
  - `set`: mehrere verschiedene Produkte zusammen arrangiert
- `confidence`: Zahl von 0 bis 1. Wie sicher bist du dir beim Motiv? Unter 0.6, wenn zwei Werte ähnlich gut passen.
- `description`: ein bis zwei sachliche Sätze auf Deutsch, was auf dem Bild zu sehen ist (Gegenstand, Farben, Umgebung).
  Keine Werbung, keine Vermutungen über Material oder Herkunft, keine Namen von Personen.
