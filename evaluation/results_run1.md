
## Résultats de l'évaluation

Modèle : gemini-3.5-flash-lite · Prompt : v2_extract · Cas : 20 (erreurs : 2)

| Métrique | Résultat |
|---|---|
| Champs correctement extraits (prix, remise, dates) | 50/54 (93%) |
| Cas avec valeur inventée (contrôle code) | 2/18 |
| Formulations trompeuses détectées, LLM seul | 7/7 (100%) |
| Formulations trompeuses détectées, regex seul | 6/7 (86%) |
| Formulations trompeuses détectées, LLM + regex | 7/7 (100%) |
| Fausses alertes (cas sans formulation trompeuse) | 0/11 |
| Temps de réponse moyen | 1.26 s |
| Coût estimé par offre | 0.000190 USD |
