# departements

**Grain** : une ligne par département (101 lignes, outre-mer inclus).
**Usage** : passer d'un département à sa région, retrouver un code à partir d'un nom.
**Mots-clés** : code du département, nom du département, région d'un département.

| Colonne | Type | Description |
|---|---|---|
| `code_departement` | VARCHAR | code |
| `nom_departement` | VARCHAR | nom |
| `code_region` | VARCHAR | code de la région |
| `nom_region` | VARCHAR | nom de la région |

## Requête type

Code du département de la Gironde :

```sql
SELECT code_departement FROM departements WHERE nom_departement ILIKE 'gironde'
```
