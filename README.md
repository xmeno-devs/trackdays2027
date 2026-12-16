# Track Days 2027

Calendario delle giornate in pista 2027 (Mugello, Misano, Cremona, Varano, Rijeka con Bobo Racing, Vallelunga in arrivo).

- `index.html`: la webapp (si apre dal telefono, tasto "Aggiorna" in alto)
- `data/events.json`: dati correnti, riscritti ogni notte
- `data/manual.json`: date raccolte a mano (Rossocorsa, Bobo Racing, 4G Moto, ecc.)
- `scripts/update.py`: legge Promo Racing, Gasss e proveliberemoto.it; controlla le altre fonti e segnala se cambiano
- `.github/workflows/update.yml`: esegue tutto ogni notte, pubblica il sito e apre una Issue (con email) se ci sono variazioni

Quando arriva l'avviso "Fonti manuali cambiate", aggiorna `data/manual.json` con le nuove date.
