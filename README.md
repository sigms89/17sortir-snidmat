# 17 sortir: sniðmát fyrir vörumyndir

Velora heldur þessu kerfi úti fyrir 17 sortir. Það setur vörumyndir 17 sorta í sniðmát B: kakan í fullri hæð og 17 sorta spjald til hægri. Myndirnar fara svo í auglýsingar á Meta í gegnum viðbótarstraum.

## Hvernig það virkar

1. GitHub Actions keyrir `snidmat/render.py` daglega kl. 04:17, og líka þegar `snidmat/` breytist.
2. Kerfið sækir allar birtar vörur úr opnu vöruviðmóti WooCommerce (`/wp-json/wc/store/v1/products`). Það þarf engin aðgangsorð.
3. Hver vara með mynd á hæðina fær 1080×1080 mynd í `docs/img/<id>.jpg`. Ferningar og breiðar myndir fá ekki sniðmát, því þær eru oftast hönnuð grafík með texta.
4. `docs/feed.csv` er viðbótarstraumur fyrir Meta. Í honum er ein lína á hverja stærð (auðkenni afbrigðis), með nýrri myndslóð og merki í `custom_label_0`: `eigin` eða `persona`. WooCommerce-viðbótin notar `custom_label_4` fyrir eigin slóð og straumurinn skrifar það gildi óbreytt.
5. Yfirlitssíðan `docs/index.html` sýnir allar myndirnar og hvað var látið óbreytt.

Aðeins nýjar eða breyttar vörur eru teiknaðar aftur (sjá `docs/manifest.json`).

## Stillingar

`snidmat/config.json` heldur utan um:
- **tilefni:** hvaða orð í nafni eða hvaða flokkur gefur hvaða tilefni á spjaldinu
- **persónur:** leitarorð fyrir kökur með persónum sem aðrir eiga
- **template_version:** þegar þessi tala breytist eru allar myndir teiknaðar aftur

## Að slökkva

Eyðið viðbótarstraumnum í Commerce Manager. Þá fá vörurnar upprunalegu myndirnar aftur í næstu sókn Meta.
