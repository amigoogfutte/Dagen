# Dagen

Holder styr på arbejdsdagen: hvor du har været, hvor længe, hvad du har lavet, og hvad du har brugt af materialer. Du fortæller det til Siri i bilen (CarPlay), og billederne lægger du ind i appen bagefter.

> "Hej Siri, Dagen"
> Hvor har du været? – *Rønningevej 12*
> Hvor længe har du været der? – *Halvanden time*
> Hvad har du lavet? – *Skiftet to vinduer i stuen*
> Hvad har du brugt af materialer, eller ingenting? – *En kasse skruer, 4 rawlplugs og en rulle pap*
> "Gemt. Rønningevej 12, 1,5 time. Skiftet to vinduer i stuen. 1 kasse skruer, 4 rawlplugs og 1 rulle pap."

Dataene ligger i din egen Home Assistant (`/config/dagen`), og hver bruger har sin egen dag. Appen virker også uden dækning og sender ændringerne senere. Siri kræver forbindelse.

Siger du "Storkelykken 131" eller "sag 1482", finder Dagen selv sagen i JCF Timer, også når vejnavnet er stavet lidt forkert. Husnummeret skal passe, og der skal kun være én åben sag på adressen. Ellers vælger du selv sagen i appen. Stedet får sagsnummeret og sagens rigtige adresse. Dagen læser kun sagerne og ændrer ikke noget i JCF Timer.

## Installation

1. Markedsplads (HACS) → ⋮ → **Brugerdefinerede repositories** → tilføj `https://github.com/amigoogfutte/Dagen` som **Integration**, og hent den.
2. Genstart Home Assistant.
3. Indstillinger → Enheder og tjenester → **Tilføj integration** → **Dagen**.
4. Åbn `https://<din-home-assistant>/dagen-start` i Safari → Del → **Føj til hjemmeskærm**.
5. Tryk på **Siri** øverst i appen, og følg trinene for at lave genvejen.

## Genvejen

Genvejen har seks handlinger: fire gange **Spørg efter input**, **Hent indhold af URL** og **Læs tekst op**.

URL'en er det hemmelige link fra appen, `/api/dagen/siri/<nøgle>`. Metoden er POST med JSON-felterne `sted`, `tid`, `lavet` og `materialer`, alle som tekst. Svaret er ren tekst, som Siri læser op. Nøglen kan kun lægge steder ind på din egen dag. Du kan altid lave en ny i appen, og så virker den gamle ikke længere.

- **Tid:** "1,5 time", "halvanden time", "tre kvarter", "en time og 20 minutter", "fra 7 til halv ti", "hele dagen" (7,75 timer, fredag 6)
- **Materialer:** "en kasse skruer, 4 rawlplugs og en rulle pap" bliver til tre linjer
- **Billeder:** nævner du billeder, minder appen dig om at lægge dem ind
- Kan tiden ikke forstås, bliver stedet gemt alligevel, og appen viser **Tid mangler**. Det, Siri hørte, kan altid ses under stedet.

## Test

`python -m pytest tests`
