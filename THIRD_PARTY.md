# Eingebundene Fremdbestandteile

Diese Bestandteile liegen im Repository. Für sie gelten ihre eigenen Lizenzen.

| Bestandteil | Ort | Lizenz | Lizenztext |
|---|---|---|---|
| Schrift Bricolage Grotesque (© 2022 The Bricolage Grotesque Project Authors) | `src/belege/web/schriften/` | SIL Open Font License 1.1 | `src/belege/web/schriften/LIZENZ-bricolage-grotesque.txt` |
| Schrift Figtree (© 2022 The Figtree Project Authors) | `src/belege/web/schriften/` | SIL Open Font License 1.1 | `src/belege/web/schriften/LIZENZ-figtree.txt` |
| XSD-Schemas der DATEV XML-Schnittstelle online (Herausgeber DATEV eG), Kopie aus OCA `l10n-germany`, Modul `datev_export_xml` (nur für Tests) | `tests/xsd/` | OCA-Modul: AGPL-3.0; Rechte an den Schemas bei DATEV eG | `tests/xsd/HERKUNFT.md` |
| Feldliste des DATEV-Buchungsstapels, abgeleitet aus [ledermann/datev](https://github.com/ledermann/datev) | `src/belege/datev/spalten.py` | MIT | siehe Projektseite |

Python-Pakete (`pyproject.toml`, nicht mitgeliefert): pypdf (BSD-3-Clause), defusedxml (PSF), aiohttp (Apache-2.0),
google-api-python-client, google-auth-oauthlib und google-cloud-storage (Apache-2.0); für Tests pytest (MIT),
pytest-asyncio und pytest-aiohttp (Apache-2.0), lxml (BSD-3-Clause), Playwright (Apache-2.0).

DATEV, Finom, Gmail und Claude sind Marken ihrer Inhaber. BuHa ist mit ihnen nicht verbunden.
