
## Résultats de l'évaluation

Modèle : gemini-3.5-flash-lite · Prompt : v2_extract · Cas : 20 (erreurs : 1)

| Métrique | Résultat |
|---|---|
| Champs correctement extraits (prix, remise, dates) | 56/57 (98%) |
| Cas avec valeur inventée (contrôle code) | 3/19 |
| Formulations trompeuses détectées, LLM seul | 8/8 (100%) |
| Formulations trompeuses détectées, regex seul | 8/8 (100%) |
| Formulations trompeuses détectées, LLM + regex | 8/8 (100%) |
| Fausses alertes (cas sans formulation trompeuse) | 0/11 |
| Temps de réponse moyen | 3.75 s |
| Coût estimé par offre | 0.000188 USD |
