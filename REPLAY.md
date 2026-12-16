# Agent futures BTC/USD TRM : rejeu d’audit

Documentation technique du rejeu historique publié par The Rebel Marketer. Ce code **rejoue un journal de décisions figé** : il ne lance pas un nouvel agent, ne prétend pas recréer une décision par un modèle et ne place aucun ordre. Aucun compte, clé, levier, ni commission d’affiliation dans le calcul.

## Reproduire

Python 3.10+ avec la bibliothèque standard. Dans ce dossier :

```bash
python -m unittest -v
python prepare_market.py --out market
python replay.py --market-dir market --output verified-report.json
```

La préparation effectue seulement des GET sur deux points d’accès publics Kraken Futures (bougies 1D et financement historique de PF_XBTUSD). Si ces URL ne sont pas directement accessibles, `prepare_market.py --raw-dir raw --out market` accepte les réponses JSON téléchargées séparément : `candle-0.json` (11–31 décembre 2025, partir du 3 pour le contexte), `candle-1.json` (1er–21 novembre 2026, partir du 24 octobre), et `funding-history.json` (chronologie en UTC, présente au moment du test). Le script déduit les dates et les ordres dans les fichiers ; voir ses deux URL et les fenêtres de `decisions.json`. Si l’historique glissant ne couvre plus ces dates, il faut une copie d’archive conforme aux empreintes ; il ne substitue pas d’autres dates.

Les données Kraken ne sont pas dans l’archive. Les empreintes SHA-256 portent sur le JSON normalisé, trié chronologiquement, nombres réels normalisés en flottants Python, clés triées, et LF final. La commande principale est hors ligne et refuse un journal ou un jeu de données dont l’empreinte diffère. Ces empreintes constatent le jeu utilisé ; elles ne sont pas une preuve d’horodatage externe.

## Ce qui est comparé

Deux fenêtres de vingt jours chacune, et non deux mois complets. La version cinq jours réévalue à chaque bloc et clôture l’ancienne position fictive, même quand la nouvelle décision est identique. La version dix jours retient la première décision de chaque paire de blocs. Les dates, le sens et la justification sont dans `decisions.json`. Au moment du rejeu initial, l’assistant recevait seulement les indicateurs calculés à partir des données antérieures (dernière clôture visible au moins vingt-quatre heures avant l’entrée) et les taux de financement antérieurs disponibles. Le journal est ensuite lu tel quel, sans être recalculé.

Le moteur contrôle le signe du témoin de tendance sur quatre jours, les tailles 0/50/100 %, la chronologie, l’unicité des entrées et les heures de financement lorsqu’une position est ouverte. Chaque fenêtre démarre sur 100 USD fictifs. Notionnel fixe sans réinvestissement. Entrée et sortie sur les ouvertures quotidiennes avec frais taker 0,05 % et glissement 0,05 % par côté. Stress : glissement 0,10 % par côté et débit prudent du financement absolu. Le calcul du financement emploie la série USD par BTC, de la première heure après l’entrée à l’heure de sortie incluse. La baisse maximale est estimée aux ouvertures quotidiennes, pas à l’intérieur des séances.

| Fenêtre | Réévaluation à 5 jours | Maintien à 10 jours |
| --- | ---: | ---: |
| 11–31 décembre 2025 | −5,55 % | −2,18 % |
| 1er–21 novembre 2026 | +9,89 % | +12,59 % |

Le moteur vérifie numériquement le rapport complet à 1e-8 près, sans arrondir en cours de calcul. Ces résultats ne démontrent ni un rendement mensuel récurrent, ni des conditions d’exécution réelles.

## Contre-calcul SQL

Après le rejeu, exécuter :

```bash
python crosscheck.py --market-dir market --output crosscheck-report.json
```

Sans appeler le premier moteur, SQLite écrit les flux de chaque position : entrée, sortie, deux commissions et financement. Il reconstruit les résultats intermédiaires, le cumul et la baisse maximale, puis compare les huit combinaisons fenêtre/scénario au rapport attendu, avec une tolérance de 1e-8. Il refuse aussi les heures de financement manquantes sur les positions actives. `negative-checks.json` consigne les tests avec un résultat volontairement modifié et une heure de financement retirée.

Deux implémentations ont concordé sur les mêmes données et conventions ; ce n’est ni un audit par un tiers, ni une validation des hypothèses ou du rendement futur.
