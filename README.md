# NBA Fantasy patarėjas

Statinis puslapis kelioms fantasy lygoms. Kiekviena lyga turi savo skiltį su savo formule: žaidėjų reitingai, komandos profilis, laisvi agentai, savaitės sudėtis ir mainų vertinimas.

## Failai

- `index.html` – visas puslapis (išdėstymas, stiliai, skaičiavimai).
- `leagues.json` – lygų sąrašas: pavadinimas, formatas, taškų formulė, startinės pozicijos, taisyklių santrauka. Nauja lyga pridedama nauju įrašu šiame faile.
- `players.csv` – sezono vidurkiai per rungtynes, dvigubi ir trigubi dubliai.
- `teams.csv` – NBA komandų pergalės ir pralaimėjimai.
- `schedule.csv` – tvarkaraštis, viena eilutė dienai (`svečiai@šeimininkai`).
- `meta.json` – kada duomenys atnaujinti.
- `scripts/update.py` – parsiunčia naujus duomenis iš Basketball-Reference (statistika, tvarkaraštis, rezultatai) ir ESPN (dubliai) ir juos patikrina.
- `.github/workflows/update.yml` – paleidžia atnaujinimą kasdien.

## Atnaujinimas

Vyksta pats kartą per dieną. Paleisti ranka: **Actions → Atnaujinti statistiką → Run workflow**.
Jei duomenys nepraeina patikros arba šaltinis užklausą užblokuoja, paleidimas baigiasi klaida, o svetainėje lieka ankstesni skaičiai.

## Svetainė

**Settings → Pages → Deploy from a branch → main / (root)**.

## Ribos

Remiamasi tik šio sezono vidurkiais. Traumų naujienų, algų ir kontraktų nėra. Kiekvienam žaidėjui žinoma viena pozicija. Komandos saugomos naršyklėje; skiltyje „Komanda“ yra kodas joms perkelti į kitą įrenginį.
