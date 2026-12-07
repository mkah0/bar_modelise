# bar_modelise
## Desccription
Dans ce projet je réalise avec `asyncio' une simulation d'un bar où un serveur qui récupère les commendes et fait le sesvise. Et un bariste qui prépare les commendes et eux deux travaillent en parallèle.

## Objectifs 
l'objectif est de:
Modéliser un petit système orienté objet (héritage, factorisation),
Ecrire du code asynchrone avec async et await,
Et se servir de asyncio.Queue, asyncio.Lock et asyncio.gather.

## Lancement
```bash```
python3 borabora.py lundi.txt
```
tail -f /tmp/borabora.log

Le programme simule un bar : un serveur et un bariste y travaillent en parallèle, en Python avec asyncio.

