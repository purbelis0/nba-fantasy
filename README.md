# NBA Fantasy patarėjas

Statinis puslapis kelioms fantasy lygoms. Kiekviena lyga turi savo skiltį su savo formule: žaidėjų reitingai, komandos profilis, laisvi agentai, savaitės sudėtis ir mainų vertinimas.

## Failai

- `index.html` – visas puslapis (išdėstymas, stiliai, skaičiavimai).
- `leagues.json` – lygų sąrašas: pavadinimas, formatas, taškų formulė, startinės pozicijos, taisyklių santrauka. Nauja lyga pridedama nauju įrašu šiame faile.
- `players.csv` – sezono vidurkiai per rungtynes, dvigubi ir trigubi dubliai.
- `teams.csv` – NBA komandų pergalės ir pralaimėjimai.
- `injuries.csv` – traumų sąrašas iš ESPN (būsena ir grįžimo data).
- `injury_log.csv` – paskutinių 7 dienų traumų sąrašo pokyčiai (kas atsirado, kas dingo).
- `history/` – kasdienės sezono sumų kopijos; iš jų skirtumo gaunamas `recent.csv` (paskutinių 7 ir 14 dienų vidurkiai). Senesnės nei 40 dienų ištrinamos.
- `history/prev/seasons.csv` – dviejų ankstesnių sezonų vidurkiai ilgalaikiam vertinimui, `history/prev/draft.csv` – paskutinių dviejų šaukimų vietos. Parsiunčiami vieną kartą; ištrynus failą, kitas atnaujinimas parsiųs iš naujo.
- `schedule.csv` – tvarkaraštis iki reguliariojo sezono pabaigos, viena eilutė dienai (`svečiai@šeimininkai`).
- `meta.json` – kada duomenys atnaujinti.
- `scripts/update.py` – parsiunčia naujus duomenis iš Basketball-Reference (statistika, tvarkaraštis, rezultatai) ir ESPN (dubliai) ir juos patikrina.
- `.github/workflows/update.yml` – paleidžia atnaujinimą kasdien.

## Atnaujinimas

Vyksta pats kartą per dieną. Paleisti ranka: **Actions → Atnaujinti statistiką → Run workflow**.
Jei Basketball-Reference neatsako arba duomenys nepraeina patikros, statistika imama iš ESPN (paleidžiant ranka galima pasirinkti `espn`). Jei nepavyksta nė iš vieno, paleidimas baigiasi klaida, o svetainėje lieka ankstesni skaičiai.

## Svetainė

**Settings → Pages → Deploy from a branch → main / (root)**.

## Ribos

Algos, savininkai ir Fantrax pozicijos įkeliami iš Fantrax CSV failo pačiame puslapyje arba suvedami ranka; į šią repozitoriją jie nepatenka. Komandos saugomos naršyklėje; skiltyje „Komanda“ yra kodas joms perkelti į kitą įrenginį.
