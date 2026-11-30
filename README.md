# NBA Fantasy patarėjas

Statinis puslapis 9 kategorijų H2H fantasy lygai: žaidėjų reitingai pagal z balus, komandos profilis, laisvi agentai, savaitės sudėtis ir mainų vertinimas.

## Failai

- `index.html` – visas puslapis (išdėstymas, stiliai, skaičiavimai).
- `players.csv` – sezono vidurkiai per rungtynes.
- `schedule.csv` – tvarkaraštis, viena eilutė dienai (`svečiai@šeimininkai`).
- `meta.json` – kada duomenys atnaujinti.
- `scripts/update.py` – parsiunčia naujus duomenis iš Basketball-Reference ir juos patikrina.
- `.github/workflows/update.yml` – paleidžia atnaujinimą kasdien.

## Atnaujinimas

Vyksta pats kartą per dieną. Paleisti ranka: **Actions → Atnaujinti statistiką → Run workflow**.
Jei duomenys nepraeina patikros arba šaltinis užklausą užblokuoja, paleidimas baigiasi klaida, o svetainėje lieka ankstesni skaičiai.

## Svetainė

**Settings → Pages → Deploy from a branch → main / (root)**.

## Ribos

Remiamasi tik šio sezono vidurkiais. Traumų naujienų nėra. Komanda saugoma naršyklėje; skiltyje „Komanda“ yra kodas jai perkelti į kitą įrenginį.
