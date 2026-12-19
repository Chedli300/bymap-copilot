# ByMap Copilote : mini copilote d'offres pour commerçants

Test de sélection PFE 2027 (IA-02). Le commerçant écrit quelques mots, le copilote produit une offre structurée (JSON validé par un schéma) et un texte de publication en français, arabe et derja. Le commerçant relit, corrige et valide. Rien n'est considéré comme publié avant cette validation.

## Captures d'écran

![Saisie](screenshots/input.png)
![Relecture](screenshots/review.png)
![Validée](screenshots/validated.png)

## Lancement

Prérequis : Python 3.12, une clé API Google AI Studio.

```bash
git clone https://github.com/Chedli300/bymap-copilot.git
cd bymap-copilot
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env      # puis mettre votre clé dans .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

1. Ouvrir http://127.0.0.1:8000/admin et créer un commerce (nom, catégorie, ville).
2. Ouvrir http://127.0.0.1:8000, choisir le commerce, saisir l'offre, cliquer sur Générer.
3. Relire les alertes et les champs « à compléter », corriger, puis Valider.

Évaluation : `python manage.py run_eval` (le tableau est écrit dans `evaluation/results.md`).

## Architecture

```
Saisie du commerçant
   -> prompts/v2_extract.txt (prompt versionné)
   -> LLM (Gemini)           copilot/llm.py
   -> validation Pydantic    copilot/schemas.py
   -> garde-fous en code     copilot/guardrails.py
   -> écran de relecture     copilot/views.py + templates
   -> validation humaine     GenerationLog (generated_json / validated_json)
```

- **Django + Bootstrap** : pile maîtrisée, formulaires et base de données intégrés.
- **Pydantic** : le JSON du modèle doit respecter le schéma, sinon la génération échoue explicitement.
- **Garde-fous à deux couches** : (1) avertissements du LLM, (2) contrôles en code : expressions régulières pour les formulations trompeuses (« gratuit », « le moins cher », « le meilleur », « 100 % garanti »), et vérification que les nombres et dates de la sortie existent dans l'entrée.
- **Traçabilité** : `GenerationLog` garde séparément ce qui a été généré et ce qui a été validé, avec modèle, version du prompt, latence et tokens.
- **Prompts** : dans `prompts/`, jamais dans le code. v1 conservé, v2 en usage.
- **Secrets** : `.env` (ignoré par git) et `.env.example`.

## Choix du modèle

Gemini (`gemini-3.5-flash-lite`) via l'offre gratuite de Google AI Studio : rapide, gratuit pour un prototype, bon en arabe. Le premier modèle essayé (`gemini-2.5-flash`) n'était plus disponible pour les nouveaux comptes : la disponibilité des modèles change vite, ce qui est une limite en soi.

## Évaluation

20 demandes fictives, 10 commerces fictifs (`evaluation/dataset.csv`), avec valeurs attendues. Quatre exécutions, avec les changements faits entre elles :

| Métrique | Run 1 | Run 2 | Run 3 | Run 4 (final) |
|---|---|---|---|---|
| Champs correctement extraits | 93 % | 100 % | 98 % | 98 % (59/60) |
| Cas avec valeur inventée (contrôle code) | 2/18 | 4/19 | 3/19 | 2/20 |
| Trompeuses détectées, LLM seul | 7/7 | 8/8 | 8/8 | 8/8 |
| Trompeuses détectées, regex seul | 6/7 | 8/8 | 8/8 | 8/8 |
| Trompeuses détectées, LLM + regex | 7/7 | 8/8 | 8/8 | 8/8 |
| Fausses alertes | 0/11 | 0/11 | 0/11 | 0/12 |
| Temps de réponse moyen | 1,26 s | 1,26 s | 3,75 s | 1,24 s |
| Coût estimé par offre | 0,00019 USD | 0,00019 USD | 0,00019 USD | 0,00019 USD |
| Cas en erreur | 2 | 1 | 1 | 0 |

Changements entre les exécutions :
- **Run 1 -> 2** : ajout de tentatives automatiques (erreurs 503 de Google), ajout du motif « prix les plus bas » dans les expressions régulières (le run 1 l'avait manqué), correction de ma métrique de dates (une seule date donnée par le commerçant était comptée comme erreur). L'amélioration est donc en partie due à la correction de mon propre test.
- **Run 2 -> 3** : le contrôle des valeurs inventées comparait les années (« 2027 ») : il ne compare plus que le jour. Il ne détecte donc plus une année inventée.
- **Run 3 -> 4** : le contrôle accepte les dates en texte libre (« 31 décembre »).

Observations honnêtes :
- Les deux cas « inventés » restants sont des faux positifs d'un contrôle strict : « moitié prix » converti en 50 (#2) et un « 1 » implicite déduit de « cahier gratuit » (#8). Je n'ai pas assoupli le contrôle davantage pour obtenir 0.
- Les sorties du modèle varient d'une exécution à l'autre : une même phrase peut être signalée une fois et pas la fois suivante.
- Le prompt seul ne suffit pas : en v1, le modèle écrivait « مجاناً » (gratuit) malgré la consigne. C'est la couche en code qui l'a détecté.
- Le coût est une estimation : les tarifs de `run_eval.py` sont à vérifier sur la page de prix de Google.
- Le run 3 a un temps moyen plus élevé à cause des nouvelles tentatives après une erreur 503.

## Limites

- Jeu de test petit (20 cas écrits par moi) : « 100 % détecté » sur 8 cas n'est pas une preuve générale, et les expressions régulières ont été ajustées sur ces mêmes cas.
- Le contrôle des valeurs inventées est volontairement simple : il ne détecte pas une année inventée, ni un nombre égal à une somme de deux nombres de l'entrée.
- Le contrôle de dates suppose que le modèle donne un jour reconnaissable.
- Qualité du derja : le derja généré n'a pas été validé par des locuteurs natifs. [À compléter si un locuteur l'a relu.]
- Les dates vagues (« ce week-end ») restent « à compléter » : le commerçant les saisit.
- Le prix n'accepte qu'un nombre dans l'écran de relecture.
- Les alertes ne bloquent pas la validation (amélioration possible : case « j'ai lu les alertes »).
- Quota de l'offre gratuite : erreurs 429 et 503 possibles.
- Aucune authentification ni publication réelle : le statut « validé » est un état en base.

## Usage de l'IA

J'ai utilisé Claude (Anthropic) comme assistant : pour planifier le projet, générer une première version du code (schéma, appel au modèle, garde-fous, vues, modèles Django, commande d'évaluation) et du prompt, et pour diagnostiquer des erreurs. J'ai exécuté et testé le code moi-même, lu les résultats, et décidé des modifications (prompt v2, tentatives automatiques, assouplissement du contrôle des dates). [Compléter avec vos propres choix et ce que vous avez compris, car vous devrez les expliquer en entretien.] Le jeu de test a été généré avec l'assistant puis relu par moi. Le modèle de production est Gemini (`gemini-3.5-flash-lite`).

## Licences et données

Données entièrement synthétiques. Bootstrap 5 (licence MIT) chargé par CDN.