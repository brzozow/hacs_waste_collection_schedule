# MPO Kraków

Support for schedules provided by [MPO Kraków](https://harmonogram.mpo.krakow.pl/), serving Kraków, Poland.

## Configuration via configuration.yaml

```yaml
waste_collection_schedule:
    sources:
    - name: mpo_krakow_pl
      args:
        street_name: Street (Ulica)
        building_number: Number (Numer)
```

### Configuration Variables

**street_name**  
*(String) (required)*  
Street name, or a distinctive part of it, as shown in the address search at <https://harmonogram.mpo.krakow.pl> (e.g. `Rytownicza` for "ul. Rytownicza").

**building_number**  
*(String) (required)*  
Building number as shown in the address search at <https://harmonogram.mpo.krakow.pl>, optionally followed by the property type shown next to the address (`DJ`, `DM`, `DB`, `DW`), e.g. `5` or `5 DJ`. The property type is only needed when the same street and number is listed more than once.

## Example

```yaml
waste_collection_schedule:
    sources:
    - name: mpo_krakow_pl
      args:
        street_name: Romanowicza
        building_number: 1 DM
```

## How to get the source argument

Search for your address at <https://harmonogram.mpo.krakow.pl>. Use the street name and the building number exactly as the search result shows them. If the result list contains the same street and number more than once, add the property type shown with your address to `building_number`.

## Returned waste types

Depending on the address, the source returns the following waste types:

- `Zmieszane` (mixed waste)
- `Bio` (organic waste)
- `Papier` (paper)
- `Tworzywa sztuczne` (plastics and metals)
- `Szkło` (glass)
- `Zielone` (garden waste)
- `Odpady kuchenne (beczka)` (kitchen waste, barrel)
